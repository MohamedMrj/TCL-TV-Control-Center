# 12 – Launcher options (Phase 9) and system tuning findings (Phase 10), 2026-12-04

Nothing was installed or changed on the TV for this document. Web findings come from search results (not hands-on testing) and some sources conflict or are undated – treat them as leads to verify.

## Phase 10 – measured on the TV (read-only; see the app's Health page)
| Area | Measured | Decision |
|---|---|---|
| Animations | window/transition/animator scale all 0.0 (already off) | nothing to gain |
| Storage | 18.0 of 22.4 GB free (80%); app caches 442 MB; biggest: Google TTS data 341 MB, launcher cache 155 MB, TCL browser cache 128 MB | do NOT clear caches (no benefit, spec forbids without proof) |
| Network | wired Ethernet; router 0.55 ms, internet (1.1.1.1) ~4 ms, 0% loss | nothing to fix |
| Display | 3840x2160 panel @60/30 Hz, UI rendered at 1080p, HDR: Dolby Vision/HDR10/HLG, ALLM on | leave untouched |
| Memory | 1.7 GiB RAM, swap 309/650 MB at idle with screensaver on; LMK/ZRAM not touched by policy | no indiscriminate cleaning |
| Screensaver | Google TV backdrop (`dreamx`) enabled, resident ~162 MB; screen-off 10 min | user choice – see below |
| CPU | `katniss` (voice assistant) 20-40% of one core while idle | protected; user uses voice -> keep |

Open per-package questions (need user decision, small gains): `dreamx` screensaver (~162 MB resident; disabling removes the Google TV ambient screensaver), `tungsten.setupwraith` (~69 MB; **do NOT disable separately** – see launcher section: it is the fallback home app).

## Phase 9 – launcher research
Candidates
- **Projectivy Launcher** (Play Store; APK mirrors). Ad-free alternative home screen, popular for Google TV. No-root method relies on an **Accessibility permission** ("Home Button Override" + "Boot on Power"). Reports (Android Authority, Gadget Hacks) say a Google TV update **appears to have broken/restricted this override** for some users; the app still opens manually. Some advanced options (freezing the stock launcher) are root-only. Premium features may be paid – verify before relying on them.
- **FLauncher** (open source, GPL-3, Flutter; GitLab original, several GitHub forks). Maintenance status unclear (sources conflict) – check commit dates before use.
- Launch Manager / Launcher Manager helper apps exist to remap Home without disabling packages (not evaluated).

Hard method (ADB disable of `com.google.android.apps.tv.launcherx` **and** `com.google.android.tungsten.setupwraith`): widely used but guides warn that doing it before a working alternative exists can leave a black screen / unusable TV; reversible via `pm enable` over ADB.

Unknown / must be tested on this TV: whether HDMI source switching, TCL input picker (`com.tcl.tvinput`/`com.tcl.tv`), voice button and Home behave correctly with a replacement; sources did not cover HDMI.

## Recommendation (staged, nothing is disabled until stage 3)
1. **Stage 1 – install only (needs the user at the TV):** install Projectivy from Play Store on the TV (or a hash-verified APK sideload via the app/ADB after approval). It does not replace the home screen by itself.
2. **Stage 2 – try without disabling anything:** enable its Home override via Accessibility; test Home button, HDMI inputs, voice, Netflix/YouTube/SmartTube launch, reboot behaviour. Roll back = turn the override off / uninstall.
3. **Stage 3 – only if stage 2 is flawless and the user wants it:** consider the ADB disable. Pre-conditions: Control Center + `adb connect` verified from the PC, `pm enable` rollback journaled, Projectivy confirmed as HOME holder (`cmd package resolve-activity -a android.intent.action.MAIN -c android.intent.category.HOME`). Never disable `setupwraith` alone.
Independent recovery: adbd runs regardless of the launcher, so `scripts/recovery/restore.ps1` (or Control Center -> Changes -> Roll back) works from the PC even with a black screen, provided the TV stays on the network (wired Ethernet here).

## Sources
- Notebookcheck – Projectivy as ad-free Google TV launcher: https://www.notebookcheck.net/The-Google-TV-launcher-is-mess-of-adverts-but-this-replacement-is-a-clean-beautiful-ad-free-alternative.1018849.0.html
- Android Authority – Google TV update blocks Projectivy override: https://www.androidauthority.com/google-tv-update-blocks-projectivy-override-3649445
- Gadget Hacks – Projectivy setup guide / update blocks workaround: https://android.gadgethacks.com/how-to/best-google-tv-launcher-replacement-projectivy-setup-guide/ , https://android.gadgethacks.com/news/google-tv-update-blocks-third-party-launcher-workaround/
- TechPP (disable launcherx + setupwraith): https://techpp.com/?p=253142
- freya.cat guide (wrong order can brick): https://freya.cat/blog/post/2025-03-11
- mustafa.net (verify HOME role before disabling): https://mustafa.net/2026/11/01/replace-google-tv-launcher-without-root/
- FLauncher (GitLab original): https://gitlab.com/flauncher/flauncher ; GitHub clone: https://github.com/svrooij/flauncher

## Launcher trial – baseline before stage 1 (2026-12-04)
- HOME resolves to `com.google.android.apps.tv.launcherx/.home.HomeActivity` (priority 2); other HOME handlers: `com.google.android.tungsten.setupwraith/.RecoveryActivity` (priority 1, fallback) and a third (unnamed in output).
- No accessibility services enabled (`enabled_accessibility_services` empty). Projectivy/FLauncher/Launcher Manager not installed. Play Store present.
- User decisions: try the launcher (stages 1-2 only, nothing disabled); KEEP the Google TV screensaver (`dreamx` stays enabled).
- Rollback for stage 2: turn off Projectivy's Home override / remove it from Accessibility settings, or `adb shell settings put secure enabled_accessibility_services ""` plus uninstall.
