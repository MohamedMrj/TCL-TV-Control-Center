"""Live monitor: low-load sampler + SQLite history (data/history/monitor.db, gitignored).

Load control: one adb call (~0.2 s) per sample, and sampling runs ONLY while a client has polled
within the last IDLE_STOP seconds (i.e. the Monitor page is open and visible). Interval is configurable.
Real values only: a metric that cannot be read is stored as NULL and shown as unavailable.
"""
import re, sqlite3, threading, time
from . import tv

DB = tv.ROOT / "data" / "history" / "monitor.db"
INTERVALS = (2, 5, 10, 30, 60)
IDLE_STOP = 20          # seconds without a client poll -> stop sampling
RETENTION_S = 7 * 86400

CMD = ("head -1 /proc/stat; grep -E '^(MemTotal|MemAvailable|SwapTotal|SwapFree):' /proc/meminfo; "
       "grep -E 'eth0:|wlan0:' /proc/net/dev; echo ==PS; ps -A -o RSS,NAME | sort -n -r | head -8; "
       "echo ==FG; dumpsys activity activities | grep -m1 ResumedActivity; echo ==N; ps -A | wc -l")

_state = {"interval": 5, "last_seen": 0.0, "running": False, "last_error": None, "prev_cpu": None, "prev_net": None}
_lock = threading.Lock()


def _db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=10)
    c.execute("""CREATE TABLE IF NOT EXISTS samples(
        ts REAL PRIMARY KEY, cpu_pct REAL, ram_used_mb REAL, ram_avail_mb REAL, swap_used_mb REAL,
        net_rx_mbps REAL, procs INTEGER, fg TEXT, top TEXT)""")
    return c


def parse(text):
    parts = re.split(r"==PS|==FG|==N", text)
    head = parts[0]
    ps, fg, n = (parts + ["", "", ""])[1:4]
    m = re.search(r"^cpu\s+(.+)$", head, re.M)
    cpu = [int(x) for x in m.group(1).split()] if m else None

    def kb(k):
        mm = re.search(rf"^{k}:\s+(\d+) kB", head, re.M)
        return int(mm.group(1)) if mm else None
    net = sum(int(x.split()[0]) for x in re.findall(r"(?:eth0|wlan0):\s*(.+)", head)) if "eth0:" in head else None
    top = []
    for line in ps.strip().splitlines():
        mm = re.match(r"\s*(\d+)\s+(\S+)", line)
        if mm:
            top.append([mm.group(2).split(":")[0][:60], round(int(mm.group(1)) / 1024, 1)])
    f = re.search(r"u0 ([\w.]+)/", fg)
    return {"cpu": cpu, "total": kb("MemTotal"), "avail": kb("MemAvailable"), "swt": kb("SwapTotal"),
            "swf": kb("SwapFree"), "net": net, "top": top, "fg": f.group(1) if f else None,
            "procs": int(n.strip()) - 1 if n.strip().isdigit() else None}


def sample_once():
    raw = tv.sh(CMD, 20)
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
    import json
    with _db() as c:
        c.execute("INSERT OR REPLACE INTO samples VALUES(?,?,?,?,?,?,?,?,?)",
                  (now, cpu_pct, ram_used, ram_avail, swap_used, rx, p["procs"], p["fg"], json.dumps(p["top"])))
        c.execute("DELETE FROM samples WHERE ts < ?", (now - RETENTION_S,))


def _loop():
    while True:
        if time.time() - _state["last_seen"] > IDLE_STOP:
            _state["running"] = False
            _state["prev_cpu"] = _state["prev_net"] = None   # avoid a bogus delta after a pause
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
    import json
    now = time.time()
    lo = since if since else now - window_s
    with _db() as c:
        rows = c.execute("SELECT ts,cpu_pct,ram_used_mb,ram_avail_mb,swap_used_mb,net_rx_mbps,procs,fg,top "
                         "FROM samples WHERE ts > ? ORDER BY ts", (lo,)).fetchall()
    keys = ("ts", "cpu", "ram_used", "ram_avail", "swap_used", "net_mbps", "procs", "fg")
    out = [dict(zip(keys, r[:8])) for r in rows]
    top = json.loads(rows[-1][8]) if rows else []
    return {"samples": out, "top": top, "interval": _state["interval"], "intervals": list(INTERVALS),
            "sampling": _state["running"], "error": _state["last_error"], "now": now}
