"""System health report (master_prompt Phase 10). STRICTLY READ-ONLY: nothing here changes the TV.

Checks: storage (incl. per-app sizes and caches), network (transport, latency, loss), display/media capabilities,
UX-related settings (animations, screensaver), memory pressure and the biggest resident apps.
Each finding is a plain statement with a status: ok / info / attention. Values are measured, never estimated.
"""
import re
from . import tv, monitor


def _ping(host, count=8):
    out = tv.sh(f"ping -c {count} -i 0.25 -W 2 {host} 2>&1 | tail -3", 30)
    loss = re.search(r"(\d+)% packet loss", out)
    rtt = re.search(r"= ([\d.]+)/([\d.]+)/([\d.]+)/", out)
    return {"host": host, "loss_pct": int(loss.group(1)) if loss else None,
            "min_ms": float(rtt.group(1)) if rtt else None, "avg_ms": float(rtt.group(2)) if rtt else None,
            "max_ms": float(rtt.group(3)) if rtt else None}


def storage():
    out = tv.sh("dumpsys diskstats", 40)
    m = re.search(r"Data-Free: (\d+)K / (\d+)K total", out)
    free, total = (int(m.group(1)), int(m.group(2))) if m else (None, None)

    def num(k):
        mm = re.search(rf"^{k}: (\d+)", out, re.M)
        return int(mm.group(1)) if mm else None

    def arr(k):
        mm = re.search(rf"^{k}: \[([^\]]*)\]", out, re.M)
        return [int(x) for x in mm.group(1).split(",") if x.strip().isdigit()] if mm else []
    names = re.search(r"^Package Names: \[([^\]]*)\]", out, re.M)
    names = [n.strip().strip('"') for n in names.group(1).split(",")] if names else []
    a, d, c = arr("App Sizes"), arr("App Data Sizes"), arr("Cache Sizes")
    rows = []
    if names and len(names) == len(a) == len(d) == len(c):
        rows = sorted(({"package": n, "app_mb": round(x / 1048576, 1), "data_mb": round(y / 1048576, 1), "cache_mb": round(z / 1048576, 1)}
                       for n, x, y, z in zip(names, a, d, c)), key=lambda r: -(r["app_mb"] + r["data_mb"] + r["cache_mb"]))[:12]
    return {"total_gb": round(total / 1048576, 1) if total else None, "free_gb": round(free / 1048576, 1) if free else None,
            "free_pct": round(100 * free / total) if total else None,
            "apps_mb": round((num("App Size") or 0) / 1048576), "app_data_mb": round((num("App Data Size") or 0) / 1048576),
            "app_cache_mb": round((num("App Cache Size") or 0) / 1048576), "top_apps": rows}


def network():
    tr = tv.sh("dumpsys connectivity | grep -m1 -oE 'ni\\{[A-Za-z]+ CONNECTED'")
    transport = (re.search(r"ni\{(\w+)", tr).group(1) if re.search(r"ni\{(\w+)", tr) else None)
    gw = re.search(r"0\.0\.0\.0/0 -> ([\d.]+)", tv.sh("dumpsys connectivity | grep -m1 -oE '0.0.0.0/0 -> [0-9.]+'"))
    res = {"transport": transport, "gateway": _ping(gw.group(1)) if gw else None, "internet": _ping("1.1.1.1")}
    if transport == "WIFI":
        r = re.search(r"rssi=(-?\d+)", tv.sh("dumpsys wifi | grep -m1 -o 'rssi=-\\?[0-9]*'"))
        res["wifi_rssi_dbm"] = int(r.group(1)) if r else None
    return res


def display():
    d = tv.sh("dumpsys display | grep -oE 'DisplayMode\\{id=[0-9]+, width=[0-9]+, height=[0-9]+, xDpi=[0-9.]+, yDpi=[0-9.]+, refreshRate=[0-9.]+' | sed 's/.*refreshRate=/fps=/'; "
              "dumpsys display | grep -m1 -oE 'mSupportedHdrTypes=\\[[0-9, ]*\\]'; "
              "dumpsys display | grep -m1 -oE 'allmSupported (true|false)'; wm size; wm density")
    hdr = re.search(r"mSupportedHdrTypes=\[([\d, ]*)\]", d)
    names = {"1": "Dolby Vision", "2": "HDR10", "3": "HLG", "4": "HDR10+"}
    types = [names.get(x.strip(), "type " + x.strip()) for x in hdr.group(1).split(",")] if hdr else []
    phys = re.search(r"Physical size: (\S+)", d)
    ov = re.search(r"Override size: (\S+)", d)
    return {"physical": phys.group(1) if phys else None, "ui_render_size": ov.group(1) if ov else (phys.group(1) if phys else None),
            "refresh_hz": sorted({round(float(x)) for x in re.findall(r"fps=([\d.]+)", d)}, reverse=True), "hdr": types,
            "allm": "allmSupported true" in d}


def settings():
    def g(ns, k):
        v = tv.sh(f"settings get {ns} {k}").strip()
        return None if v in ("", "null") else v
    return {"animation_scales": {k: g("global", k) for k in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale")},
            "screen_off_timeout_min": (int(g("system", "screen_off_timeout")) // 60000) if (g("system", "screen_off_timeout") or "").isdigit() else None,
            "screensaver_enabled": g("secure", "screensaver_enabled"), "screensaver": g("secure", "screensaver_components")}


def memory():
    raw = tv.sh("grep -E '^(MemTotal|MemAvailable|SwapTotal|SwapFree):' /proc/meminfo; echo ==PS; ps -A -o RSS,TIME,NAME", 25)
    head, _, ps = raw.partition("==PS")

    def kb(k):
        m = re.search(rf"^{k}:\s+(\d+) kB", head, re.M)
        return int(m.group(1)) if m else None
    apps = monitor.parse_ps(ps)
    cat = {p["package"]: p["category"] for p in tv.packages()}
    top = sorted(apps.items(), key=lambda kv: -kv[1][0])[:10]
    swt, swf = kb("SwapTotal"), kb("SwapFree")
    return {"ram_total_mb": round(kb("MemTotal") / 1024), "ram_available_mb": round(kb("MemAvailable") / 1024),
            "swap_used_mb": round((swt - swf) / 1024) if swt is not None and swf is not None else None,
            "swap_total_mb": round(swt / 1024) if swt else None,
            "top_resident": [{"app": n, "rss_mb": round(v[0] / 1024, 1), "category": cat.get(n, "system/other")} for n, v in top]}


def report():
    s, n, d, st, m = storage(), network(), display(), settings(), memory()
    f = []

    def add(area, status, text):
        f.append({"area": area, "status": status, "text": text})
    if s["free_pct"] is not None:
        add("Storage", "ok" if s["free_pct"] >= 20 else "attention",
            f"{s['free_gb']} GB free of {s['total_gb']} GB ({s['free_pct']}%). App caches total {s['app_cache_mb']} MB"
            + (" - clearing them would give no meaningful benefit." if s["free_pct"] >= 20 else " - consider freeing space."))
    gw, inet = n.get("gateway"), n.get("internet")
    if inet and inet["avg_ms"] is not None:
        bad = (inet["loss_pct"] or 0) > 0 or inet["avg_ms"] > 50 or (gw and gw["avg_ms"] and gw["avg_ms"] > 10)
        add("Network", "attention" if bad else "ok",
            f"{n['transport'] or '?'}: router {gw['avg_ms'] if gw else '?'} ms, internet {inet['avg_ms']} ms avg, packet loss {inet['loss_pct']}%.")
    else:
        add("Network", "attention", "Could not measure latency to the internet.")
    sc = st["animation_scales"]
    if all(v in ("0", "0.0") for v in sc.values() if v is not None):
        add("Animations", "ok", "Window, transition and animator scales are already 0 (animations off) - nothing to gain.")
    else:
        add("Animations", "info", f"Animation scales {sc}. Lower values make navigation feel faster; reversible via Settings > Developer options.")
    if d["hdr"]:
        add("Display", "ok", f"{d['physical']} panel, UI rendered at {d['ui_render_size']}; refresh {d['refresh_hz']} Hz; HDR: {', '.join(d['hdr'])}. Left untouched.")
    if m["swap_total_mb"] and m["swap_used_mb"] is not None:
        pct = round(100 * m["swap_used_mb"] / m["swap_total_mb"])
        add("Memory", "attention" if pct > 80 else "info",
            f"{m['ram_available_mb']} MB RAM available; swap {m['swap_used_mb']}/{m['swap_total_mb']} MB ({pct}%). "
            "The TV has 1.7 GiB RAM, so this is normal pressure; LMK/ZRAM settings are deliberately not touched.")
    free_candidates = [t for t in m["top_resident"] if t["category"] in ("G", "B", "C", "system/other") and t["rss_mb"] >= 40]
    if free_candidates:
        add("Background apps", "info", "Largest resident non-protected apps: " + ", ".join(f"{t['app']} ({t['rss_mb']} MB)" for t in free_candidates[:5])
            + ". Whether any can be disabled is a per-package decision (Packages page); no automatic RAM cleaning is done.")
    return {"findings": f, "storage": s, "network": n, "display": d, "settings": st, "memory": m}
