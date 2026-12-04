# CLAUDE.md — TCL TV Control Center (project handoff)

Requirements source of truth: [master_prompt.md](master_prompt.md). Task tracker: [TASKS.md](TASKS.md). **Session handoff / how to resume: [HANDOFF.md](HANDOFF.md).** Research notes: [docs/research/](docs/research/) (01–12).

## Goal
Optimize a TCL Google TV over ADB (non-root): fix browser-video lag, reduce bloat/ads, build a local PC management app. No root/bootloader/firmware/factory reset.

## Host environment (as of 2026-12-04)
- Windows 11 Home, PowerShell 7.7 (use `pwsh`), Git Bash; Node v26.14.0, npm 11.21.3, Git 2.56.1.
- **Python 3.12.10 IS installed** at `%LOCALAPPDATA%\Programs\Python\Python312\python.exe` (added to the user PATH 2026-12-04; app venv `.venv`). User approved in principle (2026-12-04): firewall changes, package disabling, launcher change, DNS changes, APK installs — in practice approve concrete batches; show the exact list first (protected list + journal always enforced). TV confirmed by user as TCL 85C61B (reports "Smart TV Pro").
- ADB: project-local `tools/platform-tools` (v1.0.41/37.0.3; zip SHA256 89D10836…09D), user-approved. `tools/` and its zip are gitignored.
- PC on Wi-Fi 192.168.1.204; Windows network profile "Public" → **inbound LAN traffic from the TV is blocked** (firewall change approved in principle but never needed/made). Workaround used: `adb reverse` tunnel + localhost server.

## Device (verified by queries)
- IP 192.168.1.209:5555 (wired **Ethernet**, Wi-Fi down), serial 4C04902905D086000, manufacturer TCL, reports model **"Smart TV Pro"** (product G10_4K_GB); user confirms it is the TCL 85C61B. Config in `config/device.local.json` (gitignored).
- Android 12 (API 31), Google TV, patch 2025-12-05, build STT2.230203.001, kernel 5.4.284, Realtek rtd6748, 4 cores (2×A55 + 2×A75), **32-bit userspace**, RAM ~1.7 GiB, swap 650 MB, /data 22 GB (4.2 GB used). CPU fixed at 1066/1200 MHz governor `performance` (vendor ceiling).
- WebView com.google.android.webview 158.0.8127.46. Launcher: stock `com.google.android.apps.tv.launcherx` still owns HOME; Projectivy (`com.spocky.projengmenu` 4.74) installed by user for a trial, Home override NOT yet enabled (see HANDOFF.md). Fallback HOME handler `com.google.android.tungsten.setupwraith` — never disable alone.
- UI already rendered at 1920x1080 (wm override) on 3840x2160 panel. GPU PowerVR. Temps & /proc/swaps not readable.
- User packages (ALL must be preserved): SmartTube, TV Bro (com.phlox.tvwebbrowser 3.1.1), SVT Play, TCL browser (com.tcl.browser 8.25 – user calls it "BrowseHere"), AdGuard (installed, inactive), Downloader, Steam Link. Disabled (11, user-approved, journaled, 2026-12-04): Prime Video, YouTube Music, tcl.channelplus + tier 1 (samba, logkit, esticker, exhibit, factory.view, repairguide, ocean.instructions, google feedback) (see docs/research/11).
- HW decoders (Realtek `OMX.realtek.video.decoder`): AVC/HEVC/VP9/AV1 etc.; vendor lists AVC 1080p = 120 fps. SW fallback `c2.android.*` exists (no AV1).

## Browser-lag investigation: state of evidence (details in docs/research)
- Lag reproduced twice (TCL browser, TV Bro) on topcinemaa "Brave" 1080p WEB-DL (H.264 1920x800, ~5 Mbps). During lag: video presented ~2.5/s, browser UI ~1.7 fps (frame p99 1.1–1.7 s), HW decoder in use, CPU ~50% idle, RAM ~400–500 MB available, no swap churn, no lmkd kills.
- **Investigation SHELVED by the user (2026-12-04) — don't push it.**
- **Rejected:** software decoding, RAM/swap exhaustion (a "freed memory" re-run still lagged), CPU saturation, network (wired; stream only ~5 Mbps), browser-app choice (both identical – same WebView), 4K UI compositing, stream bitrate for the movie, ad domains (Private DNS blocking did not help; subjective report).
- **Tested controls:** plain 1080p H.264 clips (1/4/8 Mbps) play at 60 fps with smooth UI in TV Bro. A 24 Mbps clip plays ~40% speed in WebView and is choppy in TCL native player (separate real limit for very high bitrates).
- **Leading hypothesis (weak, unproven):** the movie lag is caused by the web page/player itself, not by TV decode capability. Untried: direct embedded-player URL, TCL native web-video player, a control site. The site offers no 720p.
- Standing finding: `com.google.android.katniss:interactor` (voice assistant) AudioInputProcessor uses ~30% of one core continuously. Protected package (Category A/B) – do NOT disable without explicit approval; can be reduced via TV Assistant/“Hey Google” settings by the user.

## Safety constraints (summary — see master_prompt.md §4)
- Always `adb -s <serial>`; use `scripts/connection/common.ps1` (verifies serial+manufacturer, timeouts).
- Record original state BEFORE any change (`scripts/backup/snapshot.ps1`); journal every mutation (`data/history/changes.jsonl`) via `Write-Change`; rollback via `scripts/recovery/restore.ps1`.
- Disabling packages only via `scripts/optimization/Set-TvPackageState.ps1 -Approved` (protected-list enforced) and only with user approval for system packages. Never uninstall/clear data.
- Needs explicit approval: PC installs (Python, VLC/mpv APKs from official source with hash check), firewall/router/DNS changes, package disabling, launcher change.
- Dashboard/servers: localhost only; temp servers must self-terminate. Never fabricate measurements; label subjective observations.

## Dev commands
- Audit (read-only): `pwsh scripts/diagnostics/audit.ps1` → data/snapshots/audit-*
- State snapshot: `pwsh scripts/backup/snapshot.ps1` → backups/state-*
- Sampler: `pwsh -NoProfile -File scripts/benchmarking/sample.ps1 -Label x -DurationSec 180` → data/benchmarks/x-*.csv + .logcat.txt (mem/swap/CPU/freq/foreground app/gfxinfo jank/top procs+threads/RX bytes; logcat captures MediaCodec decoder creation, ROB frame rates, drop frames).
- Restore: `pwsh scripts/recovery/restore.ps1` (list) / `-All` / `-Id <id>` (tested on real changes).
- Control Center (pages: Overview, Monitor, Benchmarks, Packages, DNS & Privacy, Changes, Connection; open a page directly with /#bench etc.; address changes are saved only after the device there matches the pinned serial+manufacturer, private LAN IPs only; manual Disconnect sticks until Connect): desktop shortcut "TCL TV Control Center" or `pwsh scripts/run-control-center.ps1` -> http://127.0.0.1:8777 (FastAPI backend/, plain-HTML+SVG frontend/, venv .venv, monitor history data/history/monitor.db; sampler runs only while the Monitor page is open; port 8765 is used by another project; venv python.exe is a launcher - kill the process tree/port owner, not just the launcher).
- Local test server: `node scripts/benchmarking/lan-test-server.js <bindIp> <allowedIp> <file|dir> <seconds>` + `adb reverse tcp:8099 tcp:8099` (remove with `adb reverse --remove-all`).
- Git: local only, no remote. Commit trailer: `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.

## Known issues / caveats
- Sampler `top` per-process CPU is a single instantaneous snapshot (noisy; does not sum to system CPU). Load average is a constant ~25 offset (ignore).
- gfxinfo counters are cumulative since app process start; sampler resets the foreground app's counters once.
- Restore script TESTED 2026-12-04 on a real change (disable+restore of com.tcl.ocean.instructions, journal marked rolled_back, TV back to 0 disabled pkgs). Package inventory done (`scripts/diagnostics/package_inventory.py`); debloat analysis in docs/research/11.
- A TV Bro/Chrome-style page reload of a localhost URL needs `?r=N` cache-buster; test server strips queries.

## Recovery
`docs/recovery/README.md`; baseline records in `backups/state-20261204-000659` (records only – app data cannot be backed up without root).
