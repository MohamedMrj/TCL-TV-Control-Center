"""Live monitor: low-load sampler + SQLite history (data/history/monitor.db, gitignored).

Load control: one adb call (~0.2 s) per sample, and sampling runs ONLY while a client has polled
within the last IDLE_STOP seconds (i.e. the Monitor page is open and visible). Interval is configurable.
Real values only: a metric that cannot be read is stored as NULL and shown as unavailable.

Per-app data: processes are grouped by package name (text before ':'). RSS = sum of the app's processes.
CPU% = delta of cumulative CPU seconds (`ps -o TIME`, 1 s resolution -> use intervals >= 5 s for smooth values),
as a percentage of ONE core (100% = one full core; the TV has 4).
"""
import json, re, sqlite3, threading, time
from . import tv

DB = tv.ROOT / "data" / "history" / "monitor.db"
INTERVALS = (2, 5, 10, 30, 60)
IDLE_STOP = 20          # seconds without a client poll -> stop sampling
RETENTION_S = 7 * 86400
KEEP_BY_RSS, KEEP_BY_CPU = 20, 8

CMD = ("head -1 /proc/stat; grep -E '^(MemTotal|MemAvailable|SwapTotal|SwapFree):' /proc/meminfo; "
       "grep -E 'eth0:|wlan0:' /proc/net/dev; echo ==PS; ps -A -o RSS,TIME,NAME; "
       "echo ==FG; dumpsys activity activities | grep -m1 ResumedActivity")

_state = {"interval": 5, "last_seen": 0.0, "running": False, "last_error": None,
          "prev_cpu": None, "prev_net": None, "prev_app": None}
_lock = threading.Lock()


def _db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=10)
    c.execute("""CREATE TABLE IF NOT EXISTS samples(
        ts REAL PRIMARY KEY, cpu_pct REAL, ram_used_mb REAL, ram_avail_mb REAL, swap_used_mb REAL,
        net_rx_mbps REAL, procs INTEGER, fg TEXT, top TEXT)""")
    c.execute("CREATE TABLE IF NOT EXISTS app_samples(ts REAL, app TEXT, rss_mb REAL, cpu_pct REAL)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_app ON app_samples(app, ts)")
    return c


def _secs(t):
    """'HH:MM:SS' or 'D-HH:MM:SS' -> seconds"""
    m = re.match(r"(?:(\d+)-)?(\d+):(\d+):(\d+)$", t)
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return ((d * 24 + h) * 60 + mi) * 60 + s


def parse_ps(ps):
    """Group `ps -o RSS,TIME,NAME` lines by package. Returns {app: [rss_kb, cpu_s]}. Kernel threads are skipped."""
    apps = {}
    for line in ps.strip().splitlines()[1:]:
        m = re.match(r"\s*(\d+)\s+(\S+)\s+(\S+)", line)
        if not m or m.group(3).startswith("["):
            continue
        name = m.group(3).split(":")[0][:80]
        a = apps.setdefault(name, [0, 0])
        a[0] += int(m.group(1))
        a[1] += _secs(m.group(2))
    return apps


def parse(text):
    parts = re.split(r"==PS|==FG", text)
    head = parts[0]
    ps, fg = (parts + ["", ""])[1:3]
    m = re.search(r"^cpu\s+(.+)$", head, re.M)
    cpu = [int(x) for x in m.group(1).split()] if m else None

    def kb(k):
        mm = re.search(rf"^{k}:\s+(\d+) kB", head, re.M)
        return int(mm.group(1)) if mm else None
    net = sum(int(x.split()[0]) for x in re.findall(r"(?:eth0|wlan0):\s*(.+)", head)) if "eth0:" in head else None
    f = re.search(r"u0 ([\w.]+)/", fg)
    apps = parse_ps(ps)
    return {"cpu": cpu, "total": kb("MemTotal"), "avail": kb("MemAvailable"), "swt": kb("SwapTotal"),
            "swf": kb("SwapFree"), "net": net, "apps": apps, "fg": f.group(1) if f else None,
            "procs": sum(1 for l in ps.strip().splitlines()[1:]
                         if len(l.split(None, 2)) == 3 and not l.split(None, 2)[2].startswith("["))}


def app_cpu(apps, now):
    """Per-app CPU% (of one core) since the previous sample; None when unknown (first sample / process restarted)."""
    prev = _state["prev_app"]
    out = {}
    for name, (rss, cs) in apps.items():
        pct = None
        if prev and name in prev[1] and now > prev[0]:
            d = cs - prev[1][name]
            if d >= 0:
                pct = round(100 * d / (now - prev[0]), 1)
        out[name] = (round(rss / 1024, 1), pct)
    _state["prev_app"] = (now, {n: v[1] for n, v in apps.items()})
    return out


def sample_once():
    raw = tv.sh(CMD, 25)
    p = parse(raw)
    now = time.time()
    cpu_pct = None
    if p["cpu"]:
        idle = p["cpu"][3] + (p["cpu"][4] if len(p["cpu"]) > 4 else 0)
        tot = sum(p["cpu"][:8])
        if _state["prev_cpu"]:
            dt, di = tot - _state["prev_cpu"][0], idle - _state["prev_cpu"][1]
            cpu_pct = round(100 * (dt - di) / dt, 1) if dt > 0 else None
        _state["prev_cpu"] = (tot, idle)
    rx = None
    if p["net"] is not None:
        if _state["prev_net"]:
            t0, b0 = _state["prev_net"]
            if now > t0 and p["net"] >= b0:
                rx = round((p["net"] - b0) * 8 / (now - t0) / 1e6, 2)
        _state["prev_net"] = (now, p["net"])
    ram_used = round((p["total"] - p["avail"]) / 1024, 1) if p["total"] and p["avail"] else None
    ram_avail = round(p["avail"] / 1024, 1) if p["avail"] else None
    swap_used = round((p["swt"] - p["swf"]) / 1024, 1) if p["swt"] is not None and p["swf"] is not None else None
    per_app = app_cpu(p["apps"], now)
    by_rss = sorted(per_app.items(), key=lambda kv: -kv[1][0])
    keep = {n for n, _ in by_rss[:KEEP_BY_RSS]}
    keep |= {n for n, v in sorted(per_app.items(), key=lambda kv: -(kv[1][1] or 0))[:KEEP_BY_CPU] if (v[1] or 0) > 0}
    top = [[n, v[0], v[1]] for n, v in by_rss[:8]]
    with _db() as c:
        c.execute("INSERT OR REPLACE INTO samples VALUES(?,?,?,?,?,?,?,?,?)",
                  (now, cpu_pct, ram_used, ram_avail, swap_used, rx, p["procs"], p["fg"], json.dumps(top)))
        c.executemany("INSERT INTO app_samples VALUES(?,?,?,?)",
                      [(now, n, per_app[n][0], per_app[n][1]) for n in keep])
        c.execute("DELETE FROM samples WHERE ts < ?", (now - RETENTION_S,))
        c.execute("DELETE FROM app_samples WHERE ts < ?", (now - RETENTION_S,))


def _loop():
    while True:
        if time.time() - _state["last_seen"] > IDLE_STOP:
            _state["running"] = False
            _state["prev_cpu"] = _state["prev_net"] = _state["prev_app"] = None   # avoid bogus deltas after a pause
            return
        t0 = time.time()
        try:
            sample_once()
            _state["last_error"] = None
        except Exception as e:    # keep the monitor alive across transient adb failures
            _state["last_error"] = str(e)
        time.sleep(max(0.5, _state["interval"] - (time.time() - t0)))


def touch(interval=None):
    """Called by every client poll: marks the monitor as watched and starts the sampler if needed."""
    if interval in INTERVALS:
        _state["interval"] = interval
    _state["last_seen"] = time.time()
    with _lock:
        if not _state["running"]:
            _state["running"] = True
            threading.Thread(target=_loop, daemon=True, name="monitor").start()


def query(since=None, window_s=900):
    now = time.time()
    lo = since if since else now - window_s
    with _db() as c:
        rows = c.execute("SELECT ts,cpu_pct,ram_used_mb,ram_avail_mb,swap_used_mb,net_rx_mbps,procs,fg,top "
                         "FROM samples WHERE ts > ? ORDER BY ts", (lo,)).fetchall()
    keys = ("ts", "cpu", "ram_used", "ram_avail", "swap_used", "net_mbps", "procs", "fg")
    out = [dict(zip(keys, r[:8])) for r in rows]
    top = json.loads(rows[-1][8]) if rows else []
    top = [(t + [None])[:3] for t in top]          # rows stored before per-app CPU existed have 2 fields
    return {"samples": out, "top": top, "interval": _state["interval"], "intervals": list(INTERVALS),
            "sampling": _state["running"], "error": _state["last_error"], "now": now}


def app_names(window_s=3600):
    """Apps seen in the window, biggest peak memory first."""
    with _db() as c:
        rows = c.execute("SELECT app, MAX(rss_mb) m FROM app_samples WHERE ts > ? GROUP BY app ORDER BY m DESC LIMIT 60",
                         (time.time() - window_s,)).fetchall()
    return [r[0] for r in rows]


def app_series(app, window_s=900, since=None):
    if not re.fullmatch(r"[\w.\-]{1,80}", app or ""):
        raise tv.TvError("Invalid app name")
    lo = since if since else time.time() - window_s
    with _db() as c:
        rows = c.execute("SELECT ts, rss_mb, cpu_pct FROM app_samples WHERE app=? AND ts>? ORDER BY ts", (app, lo)).fetchall()
    return [{"ts": r[0], "rss": r[1], "cpu": r[2]} for r in rows]
