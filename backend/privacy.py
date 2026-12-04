"""DNS + privacy view backend.

Read paths are side-effect free. The only mutation is Private DNS (two global settings), done like the
rest of the project: journal first (same jsonl as restore.ps1), apply, verify the network still validates,
and AUTOMATICALLY roll back if it does not. Hostnames are strictly validated before they reach the shell.
"""
import re, time, uuid, json
from datetime import datetime
from . import tv

PRESETS = {
    "adguard":     {"label": "AdGuard DNS (blocks ads/trackers)", "host": "dns.adguard-dns.com"},
    "adguard_nf":  {"label": "AdGuard DNS non-filtering", "host": "unfiltered.adguard-dns.com"},
    "cloudflare":  {"label": "Cloudflare 1.1.1.1 (no filtering)", "host": "one.one.one.one"},
    "quad9":       {"label": "Quad9 (blocks malware)", "host": "dns.quad9.net"},
    "automatic":   {"label": "Automatic (router/ISP DNS, Android default)", "host": None},
}
HOST_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$")

# Fixed lists (never user input): what the lookup test resolves on the TV.
AD_DOMAINS = ["doubleclick.net", "googleads.g.doubleclick.net", "pagead2.googlesyndication.com",
              "adservice.google.com", "app-measurement.com", "ads.yahoo.com", "adnxs.com"]
CONTROL_DOMAINS = ["example.com", "youtube.com", "netflix.com", "google.com"]


def _get(ns, key):
    v = tv.sh(f"settings get {ns} {key}").strip()
    return None if v in ("", "null") else v


def state():
    mode, spec = _get("global", "private_dns_mode"), _get("global", "private_dns_specifier")
    conn = tv.sh("dumpsys connectivity | grep -m1 'PrivateDns:'; dumpsys connectivity | grep -m1 -o 'DnsAddresses: \\[[^]]*\\]'")
    m = re.search(r"PrivateDns: (\w+)", conn)
    validated = re.search(r"ValidatedPrivateDnsAddresses: \[([^\]]*)\]", conn)
    dns = re.search(r"DnsAddresses: \[([^\]]*)\]", conn)
    host = spec if mode == "hostname" else None
    preset = next((k for k, p in PRESETS.items() if p["host"] == host), "custom" if host else "automatic")
    return {
        "mode": mode or "default (automatic)", "hostname": spec, "active_private_dns": (m.group(1) == "true") if m else None,
        "validated_addresses": [a.strip() for a in validated.group(1).split(",") if a.strip()] if validated else [],
        "network_dns_servers": [a.strip().lstrip("/") for a in dns.group(1).split(",") if a.strip()] if dns else [],
        "preset": preset, "presets": {k: v["label"] for k, v in PRESETS.items()},
        "settings": {  # read-only, shown for transparency; this app does not change them
            "tcl_diagnostic_status": _get("global", "tcl_diagnostic_status"),
            "limit_ad_tracking": _get("secure", "limit_ad_tracking"),
        },
        "applied_changes": [
            {"id": c["id"], "ts": c["ts"], "type": c["type"], "target": c["target"], "new": c["new"], "reason": c.get("reason", "")}
            for c in tv.changes() if not c.get("rolled_back")],
    }


def lookup_test():
    """Resolve fixed ad/tracker and control domains on the TV. 'Blocked' = unresolved or sinkholed (0.0.0.0/127.x/::)."""
    doms = AD_DOMAINS + CONTROL_DOMAINS
    cmd = "for d in " + " ".join(doms) + "; do echo \"$d $(ping -c 1 -W 2 $d 2>&1 | head -1)\"; done"
    out = tv.sh(cmd, 60)
    res = {}
    for line in out.splitlines():
        d, _, rest = line.partition(" ")
        m = re.search(r"\(([\da-fA-F:.]+)\)", rest)
        ip = m.group(1) if m else None
        sink = ip is None or ip.startswith(("0.", "127.")) or ip in ("::", "::1")
        res[d] = {"ip": ip, "blocked": sink}
    ads = [{"domain": d, **res.get(d, {"ip": None, "blocked": True})} for d in AD_DOMAINS]
    ctl = [{"domain": d, **res.get(d, {"ip": None, "blocked": True})} for d in CONTROL_DOMAINS]
    return {"ad_domains": ads, "control_domains": ctl,
            "ads_blocked": sum(a["blocked"] for a in ads), "ads_total": len(ads),
            "controls_ok": all(not c["blocked"] for c in ctl),
            "note": "Domain-level result only; shows what DNS returns now, not what every app does."}


def _journal(target, original, new, command, rollback, reason):
    e = {"id": uuid.uuid4().hex[:8], "ts": datetime.now().astimezone().isoformat(), "serial": tv.CFG["serial"],
         "type": "setting", "target": target, "original": original or "null", "new": new, "command": command,
         "rollback": rollback, "reason": reason, "risk": "low", "rolled_back": False, "source": "control-center"}
    with open(tv.JOURNAL, "a", encoding="utf-8") as f:
        f.write(json.dumps(e, separators=(",", ":")) + "\n")
    return e["id"]


def _healthy():
    c = tv.sh("dumpsys connectivity | grep -c 'VALIDATED'; ping -c 1 -W 3 example.com 2>&1 | head -1")
    first = c.splitlines()[0].strip() if c else "0"
    return first.isdigit() and int(first) > 0 and "PING example.com" in c and "(127." not in c and "(0." not in c


def set_dns(preset, custom_host=None):
    if preset == "custom":
        host = (custom_host or "").strip().lower()
        if not HOST_RE.match(host):
            raise tv.TvError("Invalid hostname")
    elif preset in PRESETS:
        host = PRESETS[preset]["host"]
    else:
        raise tv.TvError("Unknown preset")
    cur_mode, cur_spec = _get("global", "private_dns_mode"), _get("global", "private_dns_specifier")
    if (host is None and cur_mode is None and cur_spec is None) or (host and cur_mode == "hostname" and cur_spec == host):
        return {"changed": False, "detail": "Already set"}

    def rb(key, orig):
        return f"settings delete global {key}" if orig is None else f"settings put global {key} {orig}"
    why = f"Private DNS -> {host or 'automatic'} (via Control Center)"
    ids, cmds = [], []
    if host:
        c1, c2 = f"settings put global private_dns_specifier {host}", "settings put global private_dns_mode hostname"
        ids.append(_journal("global/private_dns_specifier", cur_spec, host, c1, rb("private_dns_specifier", cur_spec), why))
        ids.append(_journal("global/private_dns_mode", cur_mode, "hostname", c2, rb("private_dns_mode", cur_mode), why))
        cmds = [c1, c2]
    else:
        c1, c2 = "settings delete global private_dns_mode", "settings delete global private_dns_specifier"
        ids.append(_journal("global/private_dns_mode", cur_mode, "(default)", c1, rb("private_dns_mode", cur_mode), why))
        ids.append(_journal("global/private_dns_specifier", cur_spec, "(default)", c2, rb("private_dns_specifier", cur_spec), why))
        cmds = [c1, c2]
    for c in cmds:
        tv.sh(c)
    time.sleep(7)
    if _healthy():
        return {"changed": True, "ids": ids, "detail": f"Applied and verified ({host or 'automatic'})"}
    # Verification failed -> automatic rollback (newest first)
    entries = tv.changes()
    for cid in reversed(ids):
        e = next(x for x in entries if x["id"] == cid)
        tv.sh(e["rollback"])
        e["rolled_back"] = True
    tv._write_journal(entries)
    raise tv.TvError("Network did not validate with that DNS - rolled back automatically")
