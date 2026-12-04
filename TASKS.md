# TASKS

Status: `todo` | `in-progress` | `blocked` | `done`. Priority P0 (highest) – P6. Updated 2026-12-04 (end of session 2).

| ID | Description | Pri | Status | Depends | Risks | Findings | Acceptance criteria |
|---|---|---|---|---|---|---|---|
| T-001 | Project scaffold, local git | P0 | done | – | none | – | Structure exists, local git only |
| T-002 | ADB on PC | P0 | done | approval (given) | – | Installed project-local | `adb version` works |
| T-003 | Connect TV (wireless debugging) | P0 | done | T-002 | – | Connected 192.168.1.209:5555 after re-authorization | `adb devices` = device |
| T-004 | Verify device identity | P0 | done | T-003 | wrong device | Serial 4C04902905D086000, TCL; model string "Smart TV Pro"; user confirmed it is the TCL 85C61B | Identity check in common.ps1 |
| T-005 | Read-only audit | P0 | done | T-004 | none | Raw dumps in data/snapshots/audit-20261204-000020; see docs/research/01,03 | Inventory done: scripts/diagnostics/package_inventory.py -> data/snapshots/inventory-20261204 (143 pkgs: A26 U7 B36 G67 C7). Per-package debloat analysis is T-010. |
| T-006 | Backup/recovery framework | P0 | done | T-005 | – | snapshot.ps1, journal, restore.ps1, Set-TvPackageState.ps1 written; restore tested 2026-12-04 with real disable+restore | Rollback verified |
| T-007 | Baseline benchmarks | P1 | in-progress | T-005 | needs user | Sampler built; runs 1–6 + controlled clips done; no Netflix/YouTube baseline recorded as reference runs | Saved baselines: idle, YouTube, Netflix, browsers |
| T-008 | Browser lag root cause | P1 | blocked (shelved by user 2026-12-04) | T-007 | – | See CLAUDE.md "state of evidence" and docs/research/05–09. Movie ~5 Mbps; platform handles 8 Mbps/60 fps; page-specific cause likely | Ranked evidence-backed causes; confirm via 720p / ad-block / direct-player tests |
| T-009 | Browser/player alternatives & mitigations | P1 | todo | T-008 | installing APKs (verified sources, approval) | Candidates: TCL browser PlayWebVideoActivity (already installed), VLC/mpv, ad blocking (TV Bro built-in / AdGuard DNS) | Tested with measurements |
| T-010 | Evidence-based debloat | P2 | done (11 pkgs disabled, user-approved; Tier-2 remainder + dreamx deliberately kept) | T-006 (rollback test) | disabling wrong package | Standing cost: katniss:interactor ~30% of a core (protected) | Per-package analysis; nothing disabled without approval |
| T-011 | Ad/privacy reduction, launcher | P3 | in-progress | T-010 | launcher recovery | Private DNS = dns.adguard-dns.com applied 2026-12-04 (6/7 test ad domains blocked); samba/logkit etc. disabled; AdGuard app unused; launcher trial: Projectivy installed by user, Home override not yet enabled (stage 2 pending, see HANDOFF.md) | Verified effects only |
| T-012 | Control Center app (backend+frontend) | P4 | in-progress (v0.6: Overview, Health report (read-only Phase 10 checks), live Monitor (+per-app RSS/CPU history), Benchmarks (record, import 15 sampler CSVs, compare), Packages, DNS & Privacy (status, block test, verified+auto-rollback provider change), Changes, Connection manager (connect/disconnect/reconnect/diagnostics/address change with identity check/pairing); desktop shortcut; run scripts/run-control-center.ps1, port 8777; remaining: launcher/performance-tuning modules from master_prompt Phase 9-10, reports, DNS view) | T-004; Python decision | Python install approval | Plan: Python+FastAPI+React (user choice) or Node fallback | Local-only, allowlisted ops, tests |
| T-013 | Final validation, docs, before/after report | P6 | done (read-only validation 2026-12-04; docs/FINAL-REPORT.md; manual TV playback checks + YouTube/Netflix baselines remain optional) | all | – | No performance gain claimed; lag unresolved | Regression matrix |
