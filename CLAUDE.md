# CLAUDE.md — TCL TV Control Center (handoff)

Source of truth for requirements: [master_prompt.md](master_prompt.md). Task tracker: [TASKS.md](TASKS.md).

## Goal
Optimize a TCL 85C61B (Google TV, 2025) over ADB, fix browser-video lag, reduce ads/bloat, and build a local PC management app. Non-root, no bootloader/firmware changes.

## Host environment (discovered 2026-12-03)
- Windows 11 Home, PowerShell 7.7, Git Bash available
- Node v26.14.0, npm 11.21.3, Git 2.56.1
- Python: NOT installed (only MS Store stub) → default backend plan is Node-based unless user approves Python
- ADB: installed project-local at tools/platform-tools (v1.0.41 / 37.0.3), user-approved 2026-12-03; zip SHA256 89D10836...09D
- PC Wi-Fi: 192.168.1.204, gateway 192.168.1.1

## Current state
- Phase 0 scaffold done, local git initialized (no remote).
- ADB connected and verified (T-003, T-004 done). Initial read-only audit captured (T-005 partial: raw dumps done, structured inventory + report pending).
- User away from PC and said "do whatever you want"; policy in master_prompt.md still applies: no disabling system packages, launcher swap, or PC installs without explicit approval. Python install method still unconfirmed.

## Safety constraints (summary — see master_prompt.md §4)
- Only ever target the verified TV serial. Always `adb -s <serial>`.
- No root/bootloader/firmware/factory reset, no app data clearing, no uninstalling; prefer `pm disable-user` with logged rollback.
- Record original state BEFORE any change. Log every mutation in `data/history/`.
- Dashboard binds to localhost only; allowlisted backend ops; no secrets in git.
- Never fabricate measurements; mark unavailable metrics as unavailable.

## Device-specific discoveries (see docs/research/01-initial-audit-findings.md)
- Connected: 192.168.1.209:5555, serial 4C04902905D086000, config in config/device.local.json (gitignored)
- Reports model "Smart TV Pro"; 85C61B unconfirmed. Android 12, Realtek rtd6748, 4 cores, 32-bit userspace, ~1.7 GiB RAM, swap ~80% full -> leading lag hypothesis = memory pressure (unproven)
- No temperatures exposed; media.codec dumpsys unavailable
- TV is on wired Ethernet (eth0), Wi-Fi is down. AdGuard app installed but no VPN/proxy/private DNS active.
- Browser lag reproduced 2026-12-04 in com.tcl.browser (see docs/research/05): HW decoder (OMX.realtek) in use, but video output fell to ~2.5 fps and UI to ~1.6 fps with CPU ~50% and RAM/swap calm. Cause not yet isolated (GPU/compositor vs UI thread vs page JS).
(none yet)

## Known issues / pending
See TASKS.md.

## Dev commands
- Snapshot: pwsh scripts/backup/snapshot.ps1 | Audit: scripts/diagnostics/audit.ps1 | Sampler: scripts/benchmarking/sample.ps1 -Label x -DurationSec 120 | Restore: scripts/recovery/restore.ps1 [-All|-Id]
- Baseline snapshot taken 2026-12-04 (backups/state-*). Journal: data/history/changes.jsonl

## Recovery
Not yet created (T-006). Planned: `scripts/recovery/` standalone PowerShell restore independent of the dashboard.
