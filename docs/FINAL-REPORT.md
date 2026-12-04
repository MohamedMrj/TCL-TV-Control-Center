# Final validation report — TCL 85C61B ("Smart TV Pro")

Written for: the user (project owner). Date: 2026-12-04. All checks below are read-only ADB queries run this session unless marked otherwise.

## 1. What was changed (all journaled, all reversible)
| Change | Count / value | Rollback |
|---|---|---|
| Packages disabled (user-approved) | 11: Prime Video, YouTube Music, TCL channelplus, samba, logkit, esticker, exhibit, factory.view, repairguide, ocean.instructions, google feedback | `pwsh scripts/recovery/restore.ps1 -All` or Changes page |
| Private DNS | `dns.adguard-dns.com` (mode `hostname`) | same; deletes both keys |
| Projectivy Launcher | installed by user; Home override NOT enabled; stock launcher owns Home | uninstall |

Nothing uninstalled, no data cleared, no root/firmware/factory reset. Launcher change was skipped by the user (stage 2/3 not done).

## 2. Regression matrix
| Area | Result | Basis |
|---|---|---|
| Device identity | PASS | TCL, G10_4K_GB, build STT2.230203.001 unchanged |
| ADB connection | PASS | `device` at 192.168.1.209:5555 |
| Disabled set matches journal | PASS | `pm list packages -d` = exactly the 11 journaled packages |
| User apps preserved | PASS | SmartTube, TV Bro, SVT Play, TCL browser, AdGuard, Downloader, Steam Link, Projectivy all installed |
| Netflix / YouTube / Play Store installed + enabled | PASS (installed) | package present, not disabled. Playback not tested |
| Voice assistant (katniss) | PASS (installed) | enabled; function not tested |
| Casting packages (mediashell, tcl.miracast, tcl.airplay2, realtek.airplay2) | PASS (installed) | enabled; an actual cast was not tested |
| Home role | PASS | stock `launcherx` still holds HOME; no accessibility services |
| Private DNS | PASS | `hostname` / `dns.adguard-dns.com`; 6/7 test ad domains blocked earlier |
| Display | PASS | 1920x1080 override on 3840x2160 panel, unchanged |
| Storage | OK | /data 20% used |
| Memory now | OK | 830 MB of 1.8 GB available, 365 MB swap free (one snapshot) |
| Recovery tooling | PASS | restore tested on real changes (earlier); journal lists the 13 live entries |
| Runtime playback / casting / voice / HDMI | MANUAL | needs someone at the TV |

## 3. Performance: before vs after
- **No before/after improvement is claimed.** The debloat and DNS changes were for privacy and clutter, not speed. Phase 10 found the TV already in good shape (animations 0, UI at 1080p, no memory pressure, no CPU saturation).
- **No baseline exists** for YouTube, Netflix or idle on the Benchmarks page, so there is nothing to compare. Add them if you want a reference (1–2 min each, Monitor/Benchmarks page).
- **Browser lag** (topcinemaa 1080p ~5 Mbps in TCL browser and TV Bro) was reproduced twice. It was **not fixed and not root-caused**; the investigation was shelved at the user's request. Ruled out: software decoding, CPU, RAM/swap, network, browser choice, 4K compositing, the movie's bitrate, DNS ad blocking (subjective). Plain 1080p clips up to 8 Mbps play at 60 fps. Leading hypothesis (unproven): the page or player itself. Details in `docs/research/05–10`.
- Standing cost: `katniss:interactor` uses ~30% of one core. Protected package, left alone. The "Hey Google" settings can reduce it.

## 4. Open items
1. Manual regression on the TV: Netflix, YouTube, SmartTube playback; cast from phone; voice button; HDMI inputs.
2. Optional baselines: YouTube, Netflix, idle.
3. Launcher (Projectivy) skipped. Uninstall it if unwanted.
4. Browser lag untested ideas: embedded-player URL, TCL native web-video player, a control site.
