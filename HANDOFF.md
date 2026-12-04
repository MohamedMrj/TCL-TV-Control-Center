# HANDOFF — read this first in a new chat

Written for: the next Claude Code session continuing this project (and the user). End of session 2: 2026-12-04.

## How to start the next chat
Paste: *"Read HANDOFF.md, CLAUDE.md and TASKS.md in this project, then continue. master_prompt.md has the full rules."* Then do the "Resume checklist". **First thing to ask the user: how did the launcher trial go (Projectivy Home override)?**

## Where we are (one paragraph)
The TV (TCL 85C61B, reports "Smart TV Pro", 192.168.1.209:5555, wired) has been modified in a small, journaled, reversible way (below). A local PC app, the **TCL TV Control Center** (desktop shortcut → http://127.0.0.1:8777), is built and covers monitor, benchmarks, packages, DNS/privacy, health report, change journal and connection management. The **browser-lag investigation is shelved by the user** (they are tired of it; do not push it). A **launcher trial** is in progress: Projectivy Launcher is installed (from Play Store) but its Home override is NOT enabled yet; the stock launcher still owns Home. Phase 10 (performance tuning) was investigated: the TV is already in good shape, nothing to change.

## Everything that has been changed on the TV (all via journal `data/history/changes.jsonl`; undo with `pwsh scripts/recovery/restore.ps1 -Id <id>` or `-All`, or the app's Changes page)
| What | Journal id | Notes |
|---|---|---|
| Disabled Prime Video `com.amazon.amazonvideo.livingroom` | b891b3fc | user doesn't use it |
| Disabled YouTube Music `com.google.android.youtube.tvmusic` | b8ce29b6 | |
| Disabled TCL free channels `com.tcl.channelplus` | 130e1c61 | |
| Tier 1 (privacy/clutter): `tv.samba.ssm.ui` 5d4d5b50 · `com.tcl.logkit` 70c3dfd3 · `com.tcl.esticker` d8ee8dd0 · `com.tcl.exhibit` 26948c9f · `com.tcl.factory.view` 5061d3b2 · `com.tcl.repairguide` 9c050c9e · `com.tcl.ocean.instructions` 9f5a7676 · `com.google.android.feedback` 7238a0c5 | see ids | user-approved batch |
| Private DNS = `dns.adguard-dns.com` (settings global `private_dns_specifier` + `private_dns_mode=hostname`) | 12745449, 33d87084 | verified; 6/7 test ad domains blocked; rollback deletes both keys. Four net-zero test entries (Cloudflare round trip) are marked rolled_back with a note |
| **Projectivy Launcher `com.spocky.projengmenu` v4.74 installed by the user via Play Store** | not journaled (user action) | HOME role still `com.google.android.apps.tv.launcherx`; accessibility services still empty at last check. Undo = uninstall |
Total disabled packages: 11. Nothing was uninstalled; no app data cleared; screensaver (`dreamx`) deliberately KEPT; animations already 0 (not changed by us).

## Launcher trial (Phase 9) — current state and next steps
- Research + sources: `docs/research/12-launcher-and-phase10-findings.md`. Baseline before the trial is recorded there too.
- **Stage 1 (install) done.** **Stage 2 pending** (needs the user at the TV): user enables Projectivy's Home-button override (Accessibility service) and tests: Home from inside an app, HDMI inputs (TV's own input button + Projectivy shortcut), voice button, Netflix/YouTube/SmartTube launch, reboot behaviour.
- Verify from PC (read-only): `adb -s 192.168.1.209:5555 shell "cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME | tail -1; settings get secure enabled_accessibility_services"`.
- Known risk: reports that a Google TV update broke the accessibility-based override for some users (undated sources). If it fails: harmless, Home just stays stock.
- Rollback stage 2: turn the Projectivy service off in TV Accessibility settings, or `adb shell settings put secure enabled_accessibility_services ""` (confirm HOME role back), then uninstall if desired.
- **Stage 3 (ADB-disable stock launcher) only if stage 2 is flawless AND the user asks.** Must disable `launcherx` and `setupwraith` together only after Projectivy demonstrably holds the HOME role; wrong order can give a black screen. **Never disable `com.google.android.tungsten.setupwraith` on its own** (it is the fallback home). adbd keeps working without a launcher, so recovery from the PC (`pm enable …`) is possible as long as the TV stays on the network (wired).

## Control Center (T-012) — how to run and what exists
- Start: desktop shortcut "TCL TV Control Center" or `pwsh scripts/run-control-center.ps1` (starts FastAPI on 127.0.0.1:8777 and opens the browser; closing its window stops it; if already running it only opens the browser).
- Pages: Overview · Monitor (live charts, SQLite history, per-app RSS/CPU) · Benchmarks (record scenario runs, imports the 15 older sampler CSVs read-only, compare overlay) · Health (read-only Phase 10 report) · Packages (searchable, disable/enable with reason; protected + user apps refused) · DNS & Privacy (status, block test, provider change with verify + auto-rollback) · Changes (journal + rollback) · Connection (connect/disconnect/reconnect/diagnostics/verified address change/pairing). Direct links like `/#bench`.
- Code: `backend/` (`tv.py` adb layer + safety, `monitor.py`, `bench.py`, `health.py`, `privacy.py`, `main.py`), `frontend/index.html` (single file, vanilla JS + hand-drawn SVG), `.venv` (fastapi, uvicorn; `backend/requirements.txt`). Data: `data/history/monitor.db`, `bench.db`, `changes.jsonl` (all gitignored).
- Safety design: localhost-only host + Origin checks, identity (serial+manufacturer) verified before use, journal-before-change, confirmations, strict validation, no shell input from users, monitor samples only while the Monitor page is open.
- **Verified:** API endpoints and guards on the real TV, DNS apply/verify/auto-rollback on the real TV, benchmark record/cancel/delete, connection flows (live + simulated mismatch), every page rendered and viewed in headless Brave (found+fixed a table-cell bug).
- **Not verified:** disable/enable/rollback clicked through the web UI itself (same backend logic verified by API/script); real wireless pairing; address change to a second real IP (tested on a temp config only). Benchmarks do not capture MediaCodec logcat lines (use `scripts/benchmarking/sample.ps1` for those).

## Evidence summary: browser lag (shelved)
Lag reproduced (TCL browser + TV Bro, topcinemaa "Brave" 1080p ~5 Mbps H.264): video ~1–2.5 fps, UI frame p99 1.1–1.75 s, HW decoder in use. Plain 1080p clips to 8 Mbps play at 60 fps; 24 Mbps is a separate real limit. Ruled out: software decode, CPU saturation, network, browser choice, 4K compositing, bitrate of the movie, **RAM/swap pressure** (a re-run with freed memory still lagged), **ad domains** (Private DNS ad blocking did not help — user's subjective report, not measured). Leading hypothesis (weak, unproven): the page/player itself. Site offers no 720p. Untried: embedded-player URL directly, TCL native web-video player (`com.tcl.browser/.portal.browse.activity.PlayWebVideoActivity`), other site as control. Details: `docs/research/05–10`.

## Next steps (priority order)
1. Ask how the launcher trial went; continue stage 2 verification with the user at the TV (see above).
2. Baselines for the report: have the user play YouTube and Netflix while recording runs on the Benchmarks page (1–2 min each; also "Idle").
3. T-013: final validation + before/after report (regression matrix: casting, voice, HDMI, apps, DNS, launcher).
4. Optional, only if the user brings it up: lag experiments above; T-009 alternatives (VLC/mpv via APK needs approval + hash check).
5. Backlog: more Control Center polish (benchmark logcat capture, reports export), per-package study of remaining Tier-2 items (`dreamx` kept by user; TCL promo packages `waterfall.overseas`, `messagebox` were not approved — ask).

## Approvals and user preferences
- User approved in principle (2026-12-04): firewall changes (none made, none needed — `adb reverse` was enough), package disabling, launcher change, DNS changes, APK installs. In practice they have been approving **concrete batches**: continue to show the exact package list/settings and get a yes before applying, then apply one at a time with a check after each. Protected list + journal always enforced.
- TV model confirmed by user: TCL 85C61B (device string "Smart TV Pro").
- User uses: screen mirroring/casting (keep Cast, Miracast, AirPlay, Realtek packages), voice assistant (keep katniss), TCL services "sometimes" (keep TCL core). Doesn't use: Prime Video, YouTube Music, TCL free channels.
- User is tired of the lag investigation and prefers moving on; answers are short. Keep replies concise, say plainly what was/wasn't verified.
- Python 3.12 is installed and on the user PATH (old shells need restart); app venv is `.venv`. Node 26 exists.

## Gotchas
- ADB targets by **address** (`-s 192.168.1.209:5555`); the hardware serial (4C04902905D086000) is only for identity verification.
- PowerShell variable names are case-insensitive (`$b` shadowed `$B`); inline `python -c "..."` with quotes gets mangled — write a script file instead. In Git Bash `sed` mangles backslashes; use Edit/Write for paths.
- The venv `python.exe` is a launcher: killing it leaves the real server child running — kill the process tree or the owner of port 8777. Port 8765 belongs to ANOTHER project of the user's; never touch it.
- The user's real Brave browser may be running (Teams window) — never kill `brave.exe` broadly. Visual checks used a throwaway headless Brave via CDP with its own profile (script lived in the session scratchpad, not in the repo).
- `el('tr', …)` in frontend wraps non-cell children in `<td>` (fixed); the page is served `Cache-Control: no-store`.
- Per-app CPU in the monitor has 1-second resolution (`ps -o TIME`): use intervals ≥ 5 s. Sampler caveats from session 1 still apply (noisy `top`, cumulative gfxinfo, ROB logcat lines only for MediaCodec path).
- Preserve ALL user apps/data (SmartTube, TV Bro, SVT Play, TCL browser, AdGuard, Downloader, Steam Link, Projectivy). Never clear data or uninstall without explicit approval.
- Raw data (benchmarks/snapshots/backups/history) is gitignored on purpose. Git is local only; don't push anywhere without asking. Commit trailer: `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.

## Resume checklist
1. `pwsh` in project root. `tools\platform-tools\adb.exe connect 192.168.1.209:5555; tools\platform-tools\adb.exe devices -l` → expect `device` (if unauthorized/offline: toggle debugging on the TV and accept the prompt; if the IP changed use the app's Connection page or edit `config/device.local.json`, serial must stay 4C04902905D086000).
2. Quick state check: `pm list packages -d` should list the 11 packages above; `settings get global private_dns_specifier` = dns.adguard-dns.com; HOME role query (see launcher section).
3. `git log --oneline | head` (latest: launcher trial baseline). `pwsh scripts/recovery/restore.ps1` lists pending journal entries.
4. Make sure nothing is left running: port 8777 free unless the user started the app; `adb reverse --list` empty.

## File map
- `master_prompt.md` requirements/rules · `CLAUDE.md` project summary · `TASKS.md` tracker · `CHANGELOG.md` history · `docs/research/01–12` evidence (10 swap analysis, 11 debloat tiers + applied changes, 12 launcher research + Phase 10 findings) · `docs/recovery/README.md`.
- Scripts: `scripts/connection/common.ps1`, `diagnostics/audit.ps1` + `package_inventory.py`, `backup/snapshot.ps1`, `optimization/Set-TvPackageState.ps1`, `recovery/restore.ps1`, `benchmarking/sample.ps1` + `lan-test-server.js`, `run-control-center.ps1`.
- App: `backend/`, `frontend/index.html`, `.venv/`. Config: `config/device.local.json` (gitignored). Snapshots: `backups/state-*` (latest 20261204-124302), `data/snapshots/inventory-20261204`.
