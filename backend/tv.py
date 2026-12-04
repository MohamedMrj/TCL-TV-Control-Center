"""ADB access layer for the TCL TV Control Center.

Safety rules (mirror scripts/connection/common.ps1 and scripts/optimization/Set-TvPackageState.ps1):
- every call pins the configured device address, identity (serial + manufacturer) is verified before use
- only fixed command strings or validated package names reach the device shell
- protected packages can never be disabled; every mutation is journaled (data/history/changes.jsonl,
  same format as the PowerShell tooling, so scripts/recovery/restore.ps1 can roll it back)
"""
import ipaddress, json, re, socket, subprocess, time, uuid, threading
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADB = ROOT / "tools" / "platform-tools" / "adb.exe"
CFG = json.loads((ROOT / "config" / "device.local.json").read_text(encoding="utf-8"))
JOURNAL = ROOT / "data" / "history" / "changes.jsonl"
_lock = threading.Lock()
_verified = False
_user_disconnected = False

PKG_RE = re.compile(r"^[a-zA-Z]\w*(\.\w+)+$")
PROTECTED = re.compile(r"^(android$|com\.android\.(systemui|settings|providers\.|vending|shell)|"
                       r"com\.google\.android\.(gms|gsf|tvlauncher|apps\.tv\.launcherx|katniss|play|webview)|"
                       r"com\.tcl\.tvinput|com\.tcl\.tv|com\.realtek|vendor\.)")
ROLLBACK_OK = re.compile(r"^(pm (enable|disable-user --user 0) \w+(\.\w+)+|"
                         r"settings put (global|secure|system) [\w.]+ \S+|settings delete (global|secure|system) [\w.]+)$")


class TvError(Exception):
    pass


def _adb(args, timeout=30):
    try:
        r = subprocess.run([str(ADB), *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise TvError(f"adb timeout after {timeout}s")
    return (r.stdout or "") + (r.stderr if r.returncode else "")


def connect():
    global _verified
    global _verified, _user_disconnected
    _adb(["connect", CFG["address"]], 15)
    state = _adb(["-s", CFG["address"], "get-state"], 15).strip()
    if state != "device":
        _verified = False
        raise TvError(f"TV not ready (state: {state or 'unreachable'})")
    ser = _adb(["-s", CFG["address"], "shell", "getprop ro.serialno"], 15).strip()
    mfr = _adb(["-s", CFG["address"], "shell", "getprop ro.product.manufacturer"], 15).strip()
    if ser != CFG["serial"] or mfr != CFG["manufacturer"]:
        _verified = False
        raise TvError("Identity mismatch - refusing to talk to this device")
    _verified = True
    return {"serial": ser, "manufacturer": mfr}


def sh(cmd, timeout=30):
    with _lock:
        if _user_disconnected:
            raise TvError("Disconnected by user - press Connect to resume")
        if not _verified:
            connect()
        return _adb(["-s", CFG["address"], "shell", cmd], timeout)


# ---------------------------------------------------------------- connection manager
ADDR_RE = re.compile(r"^(\d{1,3}(?:\.\d{1,3}){3}):(\d{1,5})$")
CFG_FILE = ROOT / "config" / "device.local.json"


def parse_addr(addr):
    """Validate 'ip:port' - private LAN IPv4 only (never a public host)."""
    m = ADDR_RE.match((addr or "").strip())
    if not m:
        raise TvError("Address must look like 192.168.1.209:5555")
    try:
        ip = ipaddress.IPv4Address(m.group(1))
    except ValueError:
        raise TvError("Invalid IP address")
    port = int(m.group(2))
    if not (1 <= port <= 65535):
        raise TvError("Invalid port")
    if not ip.is_private or ip.is_loopback:
        raise TvError("Only private LAN addresses are allowed")
    return str(ip), port


def _tcp_ok(ip, port, timeout=2.0):
    t0 = time.time()
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True, round((time.time() - t0) * 1000)
    except OSError as e:
        return False, str(e)


def disconnect():
    global _verified, _user_disconnected
    with _lock:
        _user_disconnected = True
        _verified = False
        out = _adb(["disconnect", CFG["address"]], 15).strip()
    return {"output": out}


def reconnect():
    global _verified
    with _lock:
        _adb(["disconnect", CFG["address"]], 15)
        _verified = False
    return user_connect()


def adb_info():
    ver = _adb(["version"], 10).strip().splitlines()
    return {"available": ADB.exists(), "path": str(ADB), "version": ver[0] if ver else None}


def connection_state():
    ip, port = parse_addr(CFG["address"])
    devs = _adb(["devices", "-l"], 10)
    mine = next((l for l in devs.splitlines() if l.startswith(CFG["address"])), None)
    return {"adb": adb_info(), "address": CFG["address"],
            "pinned": {"serial": CFG["serial"], "manufacturer": CFG["manufacturer"],
                       "model_reported": CFG.get("model_reported"), "model_claimed": CFG.get("model_claimed_by_user")},
            "adb_state": mine.split()[1] if mine else "not listed",
            "user_disconnected": _user_disconnected, "verified": _verified,
            "paired_unauthorized": bool(mine and "unauthorized" in mine)}


def diagnostics():
    """Step-by-step connection diagnosis with hints. Read-only."""
    steps = []

    def add(name, ok, detail, hint=""):
        steps.append({"name": name, "ok": ok, "detail": detail, "hint": hint if not ok else ""})
        return ok
    a = adb_info()
    if not add("ADB binary present", a["available"], a["version"] or a["path"], "Re-run the project's platform-tools setup."):
        return steps
    ip, port = parse_addr(CFG["address"])
    ok, d = _tcp_ok(ip, port)
    add(f"TV reachable on {ip}:{port}", ok, f"{d} ms" if ok else d,
        "Check the TV is on, Ethernet/Wi-Fi is up, and Wireless debugging is enabled. The TV's IP may have changed - use 'Change address'.")
    if not ok:
        return steps
    _adb(["connect", CFG["address"]], 15)
    st = _adb(["-s", CFG["address"], "get-state"], 15).strip()
    if not add("ADB state is 'device'", st == "device", st or "no answer",
               "If 'unauthorized': accept the prompt on the TV (or toggle debugging off/on). If 'offline': Reconnect."):
        return steps
    ser = _adb(["-s", CFG["address"], "shell", "getprop ro.serialno"], 15).strip()
    mfr = _adb(["-s", CFG["address"], "shell", "getprop ro.product.manufacturer"], 15).strip()
    add("Serial matches pinned device", ser == CFG["serial"], ser, "This is a different device - refusing to use it.")
    add("Manufacturer matches", mfr == CFG["manufacturer"], mfr, "This is a different device - refusing to use it.")
    t0 = time.time()
    echo = _adb(["-s", CFG["address"], "shell", "echo ok"], 15).strip()
    add("Shell round-trip", echo == "ok", f"{round((time.time() - t0) * 1000)} ms", "Connection is flaky - try Reconnect.")
    return steps


def set_address(new_addr):
    """Change the saved TV address. Saved ONLY if the device there is the pinned TV (serial + manufacturer)."""
    global _verified, _user_disconnected
    ip, port = parse_addr(new_addr)
    addr = f"{ip}:{port}"
    ok, d = _tcp_ok(ip, port)
    if not ok:
        raise TvError(f"Nothing answers at {addr} ({d}) - address not saved")
    _adb(["connect", addr], 15)
    if _adb(["-s", addr, "get-state"], 15).strip() != "device":
        raise TvError(f"{addr} answers but ADB is not authorized/ready - address not saved")
    ser = _adb(["-s", addr, "shell", "getprop ro.serialno"], 15).strip()
    mfr = _adb(["-s", addr, "shell", "getprop ro.product.manufacturer"], 15).strip()
    if ser != CFG["serial"] or mfr != CFG["manufacturer"]:
        _adb(["disconnect", addr], 10)
        raise TvError("Device at that address is not the pinned TV (serial/manufacturer differ) - address not saved")
    old = CFG["address"]
    if addr != old:
        CFG_FILE.with_suffix(".json.bak").write_text(CFG_FILE.read_text(encoding="utf-8"), encoding="utf-8")
        data = json.loads(CFG_FILE.read_text(encoding="utf-8"))
        data["address"] = addr
        tmp = CFG_FILE.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(CFG_FILE)
        with _lock:
            CFG["address"] = addr
            _verified = True
            _user_disconnected = False
        _adb(["disconnect", old], 10)
    return {"address": addr, "previous": old, "identity": "verified"}


def pair(host_port, code):
    """Wireless-debugging pairing (Android 11+: 'Pair device with pairing code'). Code is passed as an argument list, never via a shell."""
    ip, port = parse_addr(host_port)
    if not re.fullmatch(r"\d{6}", code or ""):
        raise TvError("Pairing code must be 6 digits")
    out = _adb(["pair", f"{ip}:{port}", code], 40).strip()
    return {"output": out, "paired": "Successfully paired" in out}


def _kb(text, key):
    m = re.search(rf"^{key}:\s+(\d+) kB", text, re.M)
    return int(m.group(1)) if m else None


def overview():
    mem = sh("cat /proc/meminfo")
    up = sh("cat /proc/uptime").split()
    fg = sh("dumpsys activity activities | grep -m1 ResumedActivity")
    m = re.search(r"u0 ([\w.]+)/", fg)
    df = sh("df /data | tail -1").split()
    ps = sh("ps -A | wc -l").strip()
    props = {k: sh(f"getprop {p}").strip() for k, p in {
        "model": "ro.product.model", "android": "ro.build.version.release",
        "build": "ro.build.display.id", "patch": "ro.build.version.security_patch"}.items()}
    dns = sh("settings get global private_dns_specifier").strip()
    total, avail = _kb(mem, "MemTotal"), _kb(mem, "MemAvailable")
    swt, swf = _kb(mem, "SwapTotal"), _kb(mem, "SwapFree")
    return {
        "device": {**props, "address": CFG["address"], "model_claimed": "TCL 85C61B"},
        "uptime_s": int(float(up[0])) if up else None,
        "ram": {"total_mb": total // 1024, "available_mb": avail // 1024} if total else None,
        "swap": {"total_mb": swt // 1024, "free_mb": swf // 1024} if swt else None,
        "storage_data": {"total_kb": int(df[1]), "used_kb": int(df[2])} if len(df) >= 5 else None,
        "foreground": m.group(1) if m else None,
        "process_count": max(int(ps) - 1, 0) if ps.isdigit() else None,
        "private_dns": dns if dns and dns != "null" else None,
        "temperature": None,  # not readable on this device (verified in audit); shown as unavailable
        "time": datetime.now().isoformat(timespec="seconds"),
    }


def _inventory():
    files = sorted((ROOT / "data" / "snapshots").glob("inventory-*/package_inventory.json"))
    if not files:
        return {}
    return {r["package"]: r for r in json.loads(files[-1].read_text(encoding="utf-8"))}


def packages():
    inv = _inventory()
    disabled = set(re.findall(r"package:([\w.]+)", sh("pm list packages -d")))
    user = set(re.findall(r"package:([\w.]+)", sh("pm list packages -3")))
    out = []
    for line in sh("pm list packages -f").splitlines():
        m = re.match(r"package:(.+)=([\w.]+)$", line.strip())
        if not m:
            continue
        p = m.group(2)
        i = inv.get(p, {})
        out.append({
            "package": p, "version": i.get("version", ""),
            "category": i.get("category") or ("U" if p in user else "?"),
            "enabled": p not in disabled, "user_installed": p in user,
            "protected": bool(PROTECTED.match(p)) or p in user,
            "rss_mb": i.get("rss_mb_running"),
        })
    return sorted(out, key=lambda r: r["package"])


def changes():
    if not JOURNAL.exists():
        return []
    return [json.loads(l) for l in JOURNAL.read_text(encoding="utf-8").splitlines() if l.strip()]


def _write_journal(entries):
    JOURNAL.write_text("".join(json.dumps(e, separators=(",", ":")) + "\n" for e in entries), encoding="utf-8")


def set_package(pkg, action, reason, risk="medium"):
    if not PKG_RE.match(pkg):
        raise TvError("Invalid package name")
    if action not in ("disable", "enable"):
        raise TvError("Invalid action")
    if action == "disable":
        if PROTECTED.match(pkg):
            raise TvError(f"{pkg} is on the protected list - refusing")
        if pkg in set(re.findall(r"package:([\w.]+)", sh("pm list packages -3"))):
            raise TvError(f"{pkg} is a user-installed app - refusing")
    was = f"package:{pkg}" in sh("pm list packages -d").split()
    cmd = f"pm disable-user --user 0 {pkg}" if action == "disable" else f"pm enable {pkg}"
    rb = f"pm enable {pkg}" if action == "disable" else f"pm disable-user --user 0 {pkg}"
    entry = {"id": uuid.uuid4().hex[:8], "ts": datetime.now().astimezone().isoformat(), "serial": CFG["serial"],
             "type": "pkg-disable", "target": pkg, "original": "disabled" if was else "enabled", "new": action,
             "command": cmd, "rollback": rb, "reason": reason, "risk": risk, "rolled_back": False, "source": "control-center"}
    with open(JOURNAL, "a", encoding="utf-8") as f:   # journal BEFORE the change
        f.write(json.dumps(entry, separators=(",", ":")) + "\n")
    out = sh(cmd)
    return {"id": entry["id"], "output": out.strip()}


def rollback(change_id):
    entries = changes()
    e = next((x for x in entries if x["id"] == change_id and not x.get("rolled_back")), None)
    if not e:
        raise TvError("No matching pending change")
    if not ROLLBACK_OK.match(e["rollback"]):
        raise TvError("Rollback command failed validation")
    out = sh(e["rollback"])
    e["rolled_back"] = True
    _write_journal(entries)
    return {"id": change_id, "output": out.strip()}


def user_connect():
    """Explicit Connect press: clears a manual disconnect, then connects + verifies identity."""
    global _user_disconnected
    _user_disconnected = False
    return connect()
