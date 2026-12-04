"""Read-only structured package inventory for the TCL TV (T-005).

Usage: python scripts/diagnostics/package_inventory.py <adb.exe> <serial> <outdir>
Only runs `pm list` / `dumpsys package` / `dumpsys meminfo` (no changes to the TV).
Writes <outdir>/package_inventory.json and package_inventory.md.
Categories are heuristics for triage, NOT a disable list:
  A protected (matches Set-TvPackageState protected pattern), U user-installed (never touch),
  B vendor/TCL/Realtek (needs per-package study), G Google/Android other, C candidate for study.
"""
import json, re, subprocess, sys, pathlib

adb, serial, out = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)

def sh(cmd, timeout=180):
    r = subprocess.run([adb, "-s", serial, "shell", cmd], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    return r.stdout

PROTECTED = re.compile(r"^(android$|com\.android\.(systemui|settings|providers\.|vending|shell)|"
                       r"com\.google\.android\.(gms|gsf|tvlauncher|apps\.tv\.launcherx|katniss|play|webview)|"
                       r"com\.tcl\.tvinput|com\.tcl\.tv$|com\.realtek|vendor\.)")

lst = sh("pm list packages -f -U")
pkgs = {}
for line in lst.splitlines():
    m = re.match(r"package:(.+)=([\w.]+)\s+uid:(\d+)", line.strip())
    if m:
        pkgs[m.group(2)] = {"apk": m.group(1), "uid": int(m.group(3))}
user = set(re.findall(r"package:([\w.]+)", sh("pm list packages -3")))
disabled = set(re.findall(r"package:([\w.]+)", sh("pm list packages -d")))

# RSS per process from dumpsys meminfo summary
rss = {}
for m in re.finditer(r"^\s*([\d,]+)K: ([\w.]+)(?::\S+)? \(pid", sh("dumpsys meminfo"), re.M):
    rss[m.group(2)] = rss.get(m.group(2), 0) + int(m.group(1).replace(",", ""))

names = sorted(pkgs)
blob = {}
CHUNK = 20
for i in range(0, len(names), CHUNK):
    part = names[i:i + CHUNK]
    cmd = "; ".join(f"echo @@{p}; dumpsys package {p}" for p in part)
    text = sh(cmd, timeout=300)
    for seg in text.split("@@")[1:]:
        name, _, body = seg.partition("\n")
        blob[name.strip()] = body

def first(rx, s, default=""):
    m = re.search(rx, s)
    return m.group(1).strip() if m else default

rows = []
for p in names:
    b = blob.get(p, "")
    flags = first(r"\n\s*flags=\[ ([^\]]*)\]", b)
    pflags = first(r"privateFlags=\[ ([^\]]*)\]", b)
    perms = re.findall(r"^\s{6,}([\w.]+): granted=true", b, re.M)
    declared_req = len(re.findall(r"android\.permission\.\w+", first(r"requested permissions:(.*?)(?:install permissions:|User \d)", b, "") if "requested permissions:" in b else ""))
    boot = "android.intent.action.BOOT_COMPLETED" in b or "LOCKED_BOOT_COMPLETED" in b
    launch = "android.intent.category.LEANBACK_LAUNCHER" in b or "android.intent.category.LAUNCHER" in b
    n_services = len(re.findall(r"^\s+[\w.]+/[\w.$]+ filter", b, re.M))
    row = {
        "package": p, "apk": pkgs[p]["apk"], "uid": pkgs[p]["uid"],
        "version": first(r"versionName=(\S+)", b),
        "installer": first(r"installerPackageName=(\S+)", b),
        "user_installed": p in user, "disabled": p in disabled,
        "system": "SYSTEM" in flags, "privileged": "PRIVILEGED" in pflags,
        "has_launcher_activity": launch, "boot_receiver": boot,
        "rss_mb_running": round(rss.get(p, 0) / 1024, 1),
        "protected_pattern": bool(PROTECTED.match(p)),
    }
    if row["user_installed"]: cat = "U"
    elif row["protected_pattern"]: cat = "A"
    elif re.match(r"^(com\.tcl|com\.realtek|com\.mediatek|vendor\.)", p) or "/vendor/" in row["apk"] or "/odm/" in row["apk"] or "/product/priv-app/TCL" in row["apk"]: cat = "B"
    elif re.match(r"^(com\.google|com\.android)", p): cat = "G"
    else: cat = "C"
    row["category"] = cat
    rows.append(row)

(out / "package_inventory.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")

by = {}
for r in rows: by.setdefault(r["category"], []).append(r)
names_c = {"A": "Protected (never disable)", "U": "User-installed (never touch)",
           "B": "Vendor TCL/Realtek (study individually)", "G": "Google/AOSP non-protected (study)",
           "C": "Other (study)"}
md = [f"# Package inventory ({len(rows)} packages, read-only)\n",
      "Heuristic triage, not a disable list. RSS = memory while currently running.\n"]
for c in "AUBGC":
    rs = sorted(by.get(c, []), key=lambda r: -r["rss_mb_running"])
    md.append(f"\n## {c} – {names_c[c]} ({len(rs)})\n")
    md.append("| package | ver | RSS MB | launcher | boot rx | priv |\n|---|---|---|---|---|---|")
    for r in rs:
        md.append(f"| {r['package']} | {r['version']} | {r['rss_mb_running']} | {'Y' if r['has_launcher_activity'] else ''} | {'Y' if r['boot_receiver'] else ''} | {'Y' if r['privileged'] else ''} |")
(out / "package_inventory.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print({c: len(v) for c, v in sorted(by.items())}, "disabled:", len(disabled))
