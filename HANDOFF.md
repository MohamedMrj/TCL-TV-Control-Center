# HANDOFF — read this first in a new chat

Written for: the next Claude Code session continuing this project (and the user). End of session 1: 2026-12-04, ~01:15.

## How to start the next chat
Paste something like: *"Read HANDOFF.md, CLAUDE.md and TASKS.md in this project, then continue. master_prompt.md has the full rules."* Then follow "Resume checklist" below.

## Where we are (one paragraph)
ADB connected and verified; read-only audit, backup/recovery scripts and a performance sampler are built; **nothing on the TV has been modified** (no packages disabled, no settings changed, no apps installed; temp test files removed). The browser-lag investigation has narrowed a lot: the TV's hardware decoder and WebView play plain 1080p H.264 at 60 fps up to ~8 Mbps with a smooth UI, and the lagging movie stream is only ~5 Mbps — so the lag is most likely **specific to the topcinemaa page/player** (scripts, ads, overlays), not a decode/RAM/CPU/network limit. Very high bitrate (24 Mbps) is a separate, real limit (slow in WebView and in TCL's native player).

## Resume checklist
1. `pwsh` in project root. Check TV: `tools\platform-tools\adb.exe connect 192.168.1.209:5555; adb devices -l` (expect `device`; if `unauthorized`/offline: on TV toggle USB/Wireless debugging, revoke authorizations, reconnect, accept prompt; if IP changed, update `config/device.local.json` – serial must stay 4C04902905D086000).
2. Dot-source `scripts/connection/common.ps1` and call `Connect-Tv` (verifies serial + manufacturer) before any device action.
3. `git log --oneline` (8 commits expected, latest about the bitrate finding + this handoff). Read `docs/research/05–09` for the evidence trail.
4. Make sure no leftovers: `adb reverse --list` empty, nothing listening on port 8099, ADB server running is fine.

## Immediate next steps (in priority order)
1. **Analyse the thread data** already captured in `data/benchmarks/movie-bitrate-20261204-010815.csv` (`top_threads` column: RenderThread / VizWebView / CrRendererMain etc.) and compare with the plain-clip runs (`bitrate-ladder-*`, `tunnel-direct-tvbro-*`).
2. **Controlled page experiments** (one variable at a time; user must start playback on the TV, sampler command in CLAUDE.md): (a) same movie at 720p if offered; (b) TV Bro with its ad-blocking on vs off; (c) open the site's embedded player/iframe URL directly (no surrounding page); (d) TCL browser's native web-video player (`com.tcl.browser/.portal.browse.activity.PlayWebVideoActivity`) — find out how it is triggered; (e) a different site with a plain player as control (authorized content only).
3. If page ads/scripts are the cause: propose DNS-level/ad-block options (needs user approval for any DNS/Private DNS change; AdGuard app is installed but inactive — check what it can do on this TV).
4. Fix the structured **package inventory** (T-005: parse `data/snapshots/audit-*/pkg_all.txt`, `dumpsys package` per package → JSON + report) and per-package analysis; **test restore.ps1 on a harmless reversible change** (e.g. toggling a non-critical *user-approved* setting) before any debloat.
5. Baselines for reference: sample YouTube and Netflix playback (same sampler) for the before/after report.
6. Backend/dashboard (P4) only after the lag work: needs the Python decision (below).

## Decisions / approvals still pending from the user
- **Python**: user chose Python+FastAPI but install method not agreed (winget/per-user installer vs. use Node 26 already installed). Ask before installing anything.
- **Windows firewall**: TV cannot reach the PC (network profile Public). No change made. Use `adb reverse` tunnel for tests, or ask before touching firewall/profile.
- Any package disabling, launcher change, DNS/router change, APK installs (VLC/mpv) — explicit approval required each time (see master_prompt.md §4).
- Confirm the TV model: device reports "Smart TV Pro"; user says 85C61B.
- The user's autonomy statement ("do whatever you want", while away) was treated as covering only the low-risk operations the master prompt already allows.

## Don't forget / gotchas
- Preserve ALL user apps/data (SmartTube, TV Bro, SVT Play, TCL browser, AdGuard, Downloader, Steam Link). Never clear data or uninstall.
- `com.google.android.katniss:interactor` (voice assistant) burns ~30% of a core always; protected. Suggest the user turn off "Hey Google"/always-listening in TV settings rather than disabling the package.
- Sampler caveats: top per-process CPU is a noisy snapshot; load average constant ~25 (ignore); gfxinfo is cumulative; ROB lines in logcat are the real video frame-rate signal (MediaCodec path only — TCL native player doesn't log them).
- Subjective vs measured: TCL native player "laggy, low fps" on the 24 Mbps clip is the user's observation, not a measurement.
- Test clips come from test-videos.co.uk (public sample); `scripts/benchmarking/lan-test-server.js` serves only whitelisted `*.mp4` names and self-terminates.
- Windows shell quirks: use the Write/Edit tools for files; `sed`-in-Git-Bash mangled backslashes once (see sample.ps1 history). Run scripts with `pwsh -NoProfile -File`.
- Raw data (benchmarks/snapshots/backups/logs) is gitignored on purpose (device identifiers). Don't push anything to a remote without asking.

## File map
- `master_prompt.md` – full requirements & rules. `CLAUDE.md` – architecture/evidence/safety summary. `TASKS.md` – tracker. `CHANGELOG.md` – history.
- `scripts/connection/common.ps1` (identity-pinned adb + change journal) · `diagnostics/audit.ps1` · `backup/snapshot.ps1` · `optimization/Set-TvPackageState.ps1` · `recovery/restore.ps1` · `benchmarking/sample.ps1`, `lan-test-server.js`.
- `docs/research/01..09` – findings; `docs/recovery/README.md` – recovery steps; `config/device.local.json` – device pin (gitignored).

## Session 2 update (2026-12-04, later) — read this before the "Immediate next steps" above (they are partly done)
- **Done:** package inventory (T-005), restore.ps1 tested on a real change, 11 packages disabled (user-approved; see docs/research/11 + `restore.ps1` for ids), Private DNS = dns.adguard-dns.com, Control Center v0.5 (desktop shortcut "TCL TV Control Center", http://127.0.0.1:8777; pages Overview, Monitor, Benchmarks, Packages, DNS & Privacy, Changes, Connection). Python 3.12 is installed (on user PATH); app venv is `.venv`.
- **Browser lag:** user shelved it. Evidence so far: NOT memory pressure (movie-freed run), NOT ad domains (DNS blocking did not help, subjective). Remaining untested ideas: embedded player URL directly, TCL native player, 720p (site has none).
- **Not done:** launcher change, performance tuning (master_prompt Phases 9-10), final report (T-013), YouTube/Netflix baselines (use Benchmarks page -> record).
- Verified UI visually via headless Brave + CDP (throwaway script; not in repo). Gotcha found: `el('tr',...)` must wrap cells in td (fixed in the helper); the page is served `no-store`.
- Gotchas: venv python.exe is a launcher (kill the process tree / port owner); port 8765 belongs to another project; the user's Brave runs with a Teams window — never kill brave.exe broadly.
