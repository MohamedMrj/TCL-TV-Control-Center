# TASKS

Status: `todo` | `in-progress` | `blocked` | `done`. Priority P0 (highest) – P6.

| ID | Description | Pri | Status | Depends | Risks | Findings | Acceptance criteria |
|---|---|---|---|---|---|---|---|
| T-001 | Create project scaffold, local git | P0 | done | – | none | Workspace was empty except master_prompt.md | Structure exists, git init local only |
| T-002 | Obtain ADB (Android platform-tools) on PC | P0 | done | user approval | Install of PC tooling needs explicit approval | adb not on PATH or in common locations; Python not installed (only MS Store stub); Node 26 / npm 11 / Git 2.56 present | `adb version` works from project-local `tools/platform-tools` |
| T-003 | Enable/confirm wireless debugging on TV; get TV IP & pairing | P0 | done | T-002 | Needs user interaction on TV | PC is on 192.168.1.204/24 (WiFi), gateway 192.168.1.1 | `adb devices` lists TV as `device` |
| T-004 | Verify device identity (manufacturer TCL, model 85C61B) and lock ADB serial | P0 | done | T-003 | Wrong device targeted | – | Identity check passes; all later commands use `-s <serial>` |
| T-005 | Read-only audit (hardware, OS, packages, processes, codecs, WebView) | P0 | in-progress | T-004 | none (read-only) | – | JSON inventory + report in reports/ |
| T-006 | Recovery/backup framework (package states, settings, change log, restore script) | P0 | done | T-005 | – | – | Restore script re-enables all modified packages/settings |
| T-007 | Baseline benchmarks (scenarios A–H) | P1 | todo | T-005 | Needs user to play videos | – | Saved baseline JSON |
| T-008 | Browser lag root-cause investigation | P1 | todo | T-007 | – | – | Ranked, evidence-backed cause list |
| T-009 | Browser/player alternatives | P1 | todo | T-008 | Installing apps (verified sources only) | – | Tested comparison |
| T-010 | Evidence-based debloat | P2 | todo | T-006,T-007 | Disabling wrong package | – | Per-package analysis + rollback |
| T-011 | Ad/privacy reduction, launcher | P3 | todo | T-010 | Launcher replacement needs recovery proof | – | Verified effects only |
| T-012 | Control Center app (backend + frontend) | P4 | todo | T-004 | – | – | Local-only, allowlisted ops, tests |
| T-013 | Final validation + docs | P6 | todo | all | – | – | Regression matrix, before/after report |
