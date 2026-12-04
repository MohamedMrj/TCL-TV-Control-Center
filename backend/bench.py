"""Benchmarks: record scenario runs, import the earlier sampler CSVs (read-only), compare runs.

A run samples the TV every `interval` seconds for `duration` seconds while YOU use the TV (the app never
starts playback or changes anything on the TV). Per sample: CPU %, RAM available, swap used, network rx,
foreground app (+ its RSS and CPU), and the foreground app's frame stats from `dumpsys gfxinfo`
(cumulative since the app's counters were reset at the start of the run; the reset only clears those counters).

Not captured here (still in scripts/benchmarking/sample.ps1): MediaCodec decoder/frame-rate logcat lines.
All numbers are measured; anything unreadable is None and shown as unavailable.
"""
import csv, json, re, sqlite3, threading, time, uuid
from datetime import datetime
from . import tv, monitor

DB = tv.ROOT / "data" / "history" / "bench.db"
CSV_DIR = tv.ROOT / "data" / "benchmarks"
SCENARIOS = ["Idle", "Normal navigation", "YouTube playback", "Netflix playback", "TV Bro browsing",
             "Problematic browser playback", "Alternative browser playback", "External video player", "Custom"]
FIELDS = ("t", "cpu", "ram_avail", "swap_used", "net_mbps", "fg", "fg_rss", "fg_cpu", "jank", "p50", "p90", "p99")
_run = {"active": False, "cancel": False, "id": None, "label": None, "start": 0, "duration": 0, "samples": 0, "fg": None, "error": None}
_lock = threading.Lock()


def _db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=10)
    c.execute("""CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, label TEXT, scenario TEXT, notes TEXT,
        start_ts REAL, duration_s INTEGER, interval_s INTEGER, status TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS samples(run_id TEXT, t REAL, cpu REAL, ram_avail REAL, swap_used REAL,
        net_mbps REAL, fg TEXT, fg_rss REAL, fg_cpu REAL, jank REAL, p50 REAL, p90 REAL, p99 REAL)""")
    c.execute("CREATE INDEX IF NOT EXISTS ix_s ON samples(run_id, t)")
    return c


def _pct(vals, q):
    v = sorted(x for x in vals if x is not None)
    if not v:
        return None
    return v[min(len(v) - 1, int(round(q * (len(v) - 1))))]


def summarize(rows):
    def col(k):
        return [r[k] for r in rows if r.get(k) is not None]

    def avg(v):
        return round(sum(v) / len(v), 1) if v else None
    fgs = [r["fg"].split("/")[0] for r in rows if r.get("fg")]
    main = max(set(fgs), key=fgs.count) if fgs else None
    last = {k: next((r[k] for r in reversed(rows) if r.get(k) is not None), None) for k in ("jank", "p50", "p90", "p99")}
    return {
        "samples": len(rows), "duration_s": round(rows[-1]["t"] - rows[0]["t"]) if len(rows) > 1 else 0,
        "cpu_avg": avg(col("cpu")), "cpu_p95": _pct(col("cpu"), 0.95),
        "ram_avail_min": min(col("ram_avail")) if col("ram_avail") else None,
        "swap_used_max": max(col("swap_used")) if col("swap_used") else None,
        "net_avg_mbps": avg(col("net_mbps")), "main_app": main,
        "jank_pct": last["jank"], "p50_ms": last["p50"], "p90_ms": last["p90"], "p99_ms": last["p99"],
        "p99_max_ms": max(col("p99")) if col("p99") else None,
    }


# ---------------------------------------------------------------- recorded runs
def _gfx(pkg):
    out = tv.sh(f"dumpsys gfxinfo {pkg} | grep -E 'Total frames rendered|Janky frames|50th|90th|99th'", 15)

    def n(rx):
        m = re.search(rx, out)
        return float(m.group(1)) if m else None
    return {"jank": n(r"Janky frames: \d+ \(([\d.]+)%\)"), "p50": n(r"50th percentile: (\d+)ms"),
            "p90": n(r"90th percentile: (\d+)ms"), "p99": n(r"99th percentile: (\d+)ms")}


def _runner(rid, duration, interval):
    prev_cpu = prev_net = prev_app = None
    seen_fg = set()
    t_start = time.time()
    try:
        while time.time() - t_start < duration and not _run["cancel"]:
            t0 = time.time()
            p = monitor.parse(tv.sh(monitor.CMD, 25))
            now = time.time()
            cpu = rx = None
            if p["cpu"]:
                idle = p["cpu"][3] + (p["cpu"][4] if len(p["cpu"]) > 4 else 0)
                tot = sum(p["cpu"][:8])
                if prev_cpu and tot > prev_cpu[0]:
                    cpu = round(100 * ((tot - prev_cpu[0]) - (idle - prev_cpu[1])) / (tot - prev_cpu[0]), 1)
                prev_cpu = (tot, idle)
            if p["net"] is not None:
                if prev_net and p["net"] >= prev_net[1] and now > prev_net[0]:
                    rx = round((p["net"] - prev_net[1]) * 8 / (now - prev_net[0]) / 1e6, 2)
                prev_net = (now, p["net"])
            fg = p["fg"]
            fg_rss = fg_cpu = None
            if fg and fg in p["apps"]:
                rss, cs = p["apps"][fg]
                fg_rss = round(rss / 1024, 1)
                if prev_app and prev_app[0] == fg and cs >= prev_app[2] and now > prev_app[1]:
                    fg_cpu = round(100 * (cs - prev_app[2]) / (now - prev_app[1]), 1)
                prev_app = (fg, now, cs)
            gfx = {"jank": None, "p50": None, "p90": None, "p99": None}
            if fg and tv.PKG_RE.match(fg):
                if fg not in seen_fg:          # clear this app's frame counters once so stats reflect the run
                    tv.sh(f"dumpsys gfxinfo {fg} reset", 15)
                    seen_fg.add(fg)
                else:
                    gfx = _gfx(fg)
            ram_avail = round(p["avail"] / 1024, 1) if p["avail"] else None
            swap_used = round((p["swt"] - p["swf"]) / 1024, 1) if p["swt"] is not None and p["swf"] is not None else None
            with _db() as c:
                c.execute("INSERT INTO samples VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (rid, round(now - t_start, 1), cpu, ram_avail, swap_used, rx, fg, fg_rss, fg_cpu,
                           gfx["jank"], gfx["p50"], gfx["p90"], gfx["p99"]))
            _run["samples"] += 1
            _run["fg"] = fg
            time.sleep(max(0.2, interval - (time.time() - t0)))
        status = "cancelled" if _run["cancel"] else "done"
    except Exception as e:
        _run["error"] = str(e)
        status = "failed"
    with _db() as c:
        c.execute("UPDATE runs SET status=?, duration_s=? WHERE id=?", (status, round(time.time() - t_start), rid))
    _run["active"] = False


def start(label, scenario, duration, interval, notes=""):
    label = (label or "").strip()[:60]
    if not label:
        raise tv.TvError("Label required")
    if scenario not in SCENARIOS:
        raise tv.TvError("Unknown scenario")
    if not (30 <= duration <= 900):
        raise tv.TvError("Duration must be 30-900 s")
    if interval not in (2, 5, 10):
        raise tv.TvError("Interval must be 2, 5 or 10 s")
    with _lock:
        if _run["active"]:
            raise tv.TvError("A benchmark is already running")
        tv.sh("echo ok", 15)                                  # fail early if the TV is not reachable
        rid = uuid.uuid4().hex[:8]
        with _db() as c:
            c.execute("INSERT INTO runs VALUES(?,?,?,?,?,?,?,?)",
                      (rid, label, scenario, (notes or "")[:300], time.time(), duration, interval, "running"))
        _run.update(active=True, cancel=False, id=rid, label=label, start=time.time(), duration=duration,
                    samples=0, fg=None, error=None)
        threading.Thread(target=_runner, args=(rid, duration, interval), daemon=True, name="bench").start()
    return {"id": rid}


def status():
    return {**_run, "elapsed": round(time.time() - _run["start"]) if _run["active"] else None}


def cancel():
    _run["cancel"] = True
    return {"cancelling": _run["active"]}


# ---------------------------------------------------------------- imported sampler CSVs (read-only)
_csv_cache = {}


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _csv_rows(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        raw = list(csv.DictReader(fh))
    rows, t0, prev_net = [], None, None
    for r in raw:
        try:
            ts = datetime.fromisoformat(r["ts"]).timestamp()
        except (KeyError, ValueError):
            continue
        t0 = t0 or ts
        m_tot, m_idle = re.search(r"(\d+)%cpu", r.get("cpu_line", "")), re.search(r"(\d+)%idle", r.get("cpu_line", ""))
        cpu = round(100 * (1 - int(m_idle.group(1)) / int(m_tot.group(1))), 1) if m_tot and m_idle and int(m_tot.group(1)) else None
        avail, sf, st = _f(r.get("mem_avail_kb")), _f(r.get("swap_free_kb")), _f(r.get("swap_total_kb"))
        rx_b = sum(x for x in (_f(r.get("rx_eth0_bytes")), _f(r.get("rx_wlan0_bytes"))) if x is not None) if r.get("rx_eth0_bytes") is not None else None
        net = None
        if rx_b is not None and prev_net and rx_b >= prev_net[1] and ts > prev_net[0]:
            net = round((rx_b - prev_net[1]) * 8 / (ts - prev_net[0]) / 1e6, 2)
        if rx_b is not None:
            prev_net = (ts, rx_b)
        rows.append({"t": round(ts - t0, 1), "cpu": cpu, "ram_avail": round(avail / 1024, 1) if avail else None,
                     "swap_used": round((st - sf) / 1024, 1) if st and sf is not None else None, "net_mbps": net,
                     "fg": (r.get("fg_activity") or "").split("/")[0] or None, "fg_rss": None, "fg_cpu": None,
                     "jank": _f(r.get("fg_janky_pct")), "p50": _f(r.get("fg_p50_ms")), "p90": _f(r.get("fg_p90_ms")),
                     "p99": _f(r.get("fg_p99_ms"))})
    return rows


def _csv_files():
    return {"csv-" + p.stem: p for p in sorted(CSV_DIR.glob("*.csv"))} if CSV_DIR.exists() else {}


# ---------------------------------------------------------------- listing / comparison
def runs():
    out = []
    with _db() as c:
        for r in c.execute("SELECT id,label,scenario,notes,start_ts,duration_s,interval_s,status FROM runs ORDER BY start_ts DESC"):
            rows = [dict(zip(FIELDS, x)) for x in c.execute(
                "SELECT t,cpu,ram_avail,swap_used,net_mbps,fg,fg_rss,fg_cpu,jank,p50,p90,p99 FROM samples WHERE run_id=? ORDER BY t", (r[0],))]
            out.append({"id": r[0], "source": "recorded", "label": r[1], "scenario": r[2], "notes": r[3],
                        "when": datetime.fromtimestamp(r[4]).isoformat(timespec="seconds"), "status": r[7],
                        "summary": summarize(rows) if rows else None})
    for rid, p in _csv_files().items():
        key = (p.stat().st_mtime, p.stat().st_size)
        if rid not in _csv_cache or _csv_cache[rid][0] != key:
            rows = _csv_rows(p)
            _csv_cache[rid] = (key, summarize(rows) if rows else None)
        out.append({"id": rid, "source": "sampler CSV (read-only)", "label": p.stem, "scenario": "", "notes": "",
                    "when": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds"), "status": "imported",
                    "summary": _csv_cache[rid][1]})
    return sorted(out, key=lambda x: x["when"], reverse=True)


def _rows_for(rid):
    files = _csv_files()
    if rid in files:
        return _csv_rows(files[rid])
    if not re.fullmatch(r"[0-9a-f]{8}", rid or ""):
        raise tv.TvError("Unknown run")
    with _db() as c:
        if not c.execute("SELECT 1 FROM runs WHERE id=?", (rid,)).fetchone():
            raise tv.TvError("Unknown run")
        return [dict(zip(FIELDS, x)) for x in c.execute(
            "SELECT t,cpu,ram_avail,swap_used,net_mbps,fg,fg_rss,fg_cpu,jank,p50,p90,p99 FROM samples WHERE run_id=? ORDER BY t", (rid,))]


def compare(ids):
    ids = [i for i in ids if i][:6]
    if not ids:
        raise tv.TvError("Select at least one run")
    listing = {r["id"]: r for r in runs()}
    res = []
    for i in ids:
        rows = _rows_for(i)
        step = max(1, len(rows) // 400)
        res.append({"id": i, "label": listing.get(i, {}).get("label", i), "summary": summarize(rows) if rows else None,
                    "series": [{k: r[k] for k in ("t", "cpu", "ram_avail", "swap_used", "net_mbps", "p99", "jank")} for r in rows[::step]]})
    return res


def delete(rid):
    if not re.fullmatch(r"[0-9a-f]{8}", rid or ""):
        raise tv.TvError("Only recorded runs can be deleted")
    if _run["active"] and _run["id"] == rid:
        raise tv.TvError("Run is in progress")
    with _db() as c:
        c.execute("DELETE FROM samples WHERE run_id=?", (rid,))
        n = c.execute("DELETE FROM runs WHERE id=?", (rid,)).rowcount
    if not n:
        raise tv.TvError("Unknown run")
    return {"deleted": rid}
