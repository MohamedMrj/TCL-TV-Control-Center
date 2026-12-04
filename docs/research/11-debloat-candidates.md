# 11 – Debloat candidate analysis (T-010), 2026-12-04

Based on `data/snapshots/inventory-20261204` (143 packages, 0 disabled) and the user's answers: **uses screen mirroring + casting, uses the voice assistant, sometimes uses TCL's own services**.

**Evidence caveat:** roles below are inferred from package names, install paths and the inventory (running RSS, launcher/boot flags). Package purpose for the TCL-specific names is NOT verified from documentation. Each candidate must be tested with a disable -> observe -> keep/rollback cycle, one package at a time. Disabling is `pm disable-user` only (journaled, reversible by `restore.ps1`, which was tested on a real change).

## Never touch (user needs or system-critical)
- Casting/mirroring: `com.google.android.apps.mediashell` (Cast), `com.tcl.miracast`, `com.tcl.airplay2`, `com.realtek.airplay2.daemon` and other `com.realtek.*`.
- Voice: `com.google.android.katniss*`, `com.tcl.smartalexa`, `com.google.android.tv.remote.service` (remote/mic), `com.google.android.tts`.
- Input/accessibility: Gboard (`inputmethod.latin`), `com.tcl.inputmethod.international`, TalkBack.
- TCL core and services used "sometimes": `com.tcl.ttvs`, `com.tcl.systemserver`, `com.tcl.UpdatePeripheral`, `com.tcl.tv*`, `com.tcl.providers.config`, `com.tcl.globalkeyoverlay`, `com.tcl.hearaid`, `com.tcl.suspension`, `com.tcl.t_solo`, `com.tcl.partnercustomizer`, `com.tcl.initsetup`, `com.tcl.gamebar`, `com.tcl.autopair`.
- All overlays/RRO, networkstack, wifi, bluetooth, permissioncontroller, packageinstaller, keychain, settings, webview, gms, vending, launcher.
- All 7 user-installed apps.

## Tier 1 – best candidates (low functional risk, ad/privacy/clutter value)
| Package | Inferred role | Why a candidate | Risk |
|---|---|---|---|
| `tv.samba.ssm.ui` | Samba TV (automatic content recognition / viewing-data collection) | privacy; not needed for any feature | low |
| `com.tcl.logkit` | TCL logging/diagnostics | telemetry, background | low |
| `com.tcl.esticker` | e-sticker (retail energy-label display) | retail overlay | low |
| `com.tcl.exhibit` | exhibition/retail-demo mode | not needed at home | low |
| `com.tcl.factory.view` | factory test UI | not needed | low |
| `com.tcl.repairguide` | repair guide | rarely needed | low |
| `com.tcl.ocean.instructions` | built-in manual (already used for rollback test) | clutter | low |
| `com.google.android.feedback` | feedback reporter | telemetry | low |

## Tier 2 – possible ad/promo reduction, needs user decision (functionality may change)
| Package | Inferred role | Question for user |
|---|---|---|
| `com.tcl.channelplus` | TCL free channels (ads) | Do you watch TCL live channels? |
| `com.tcl.waterfall.overseas` | TCL home content/promo feed | Is it shown on the home screen? |
| `com.tcl.messagebox` | TCL push messages/promos | notifications from TCL OK to lose? |
| `com.tcl.usercenter`, `com.tcl.useragreement`, `com.tcl.interactive`, `com.tcl.dashboard`, `com.tcl.guard`, `com.tcl.magiconnectfree`, `com.tcl.ui_mediaCenter`, `com.tcl.tv.tclhome_passive` | TCL accounts, agreements, interaction, dashboards, remote-app link, media center | "sometimes use TCL services" – unknown which; test one at a time |
| `com.amazon.amazonvideo.livingroom`, `com.google.android.videos`, `com.google.android.youtube.tvmusic` | Prime Video / Google TV store / YouTube Music | only if you never use them |
| `com.netflix.ninja`, `com.netflix.tokenmanager` | Netflix | NO if you use Netflix |

## Tier 3 – technically optional, negligible benefit (skip)
printspooler, htmlviewer, wallpaper.livepicker, dynsystem, sharedstoragebackup, localtransport, backupconfirm, soundpicker, managedprovisioning, syncadapters.calendar, onetimeinitializer, partnersetup. Mostly 0 MB running; risk > value.

## Expected effect (honest)
- Running RSS of the Tier 1 set is ~0 MB (they are not resident), so **no meaningful RAM/performance gain**; value is privacy (Samba, logkit) and clutter.
- The memory hogs (`ttvs` 200 MB, mediashell, dreamx 155 MB, hearaid) are in the keep list or unclear. `com.google.android.apps.tv.dreamx` (screensaver) is a possible Tier-2 item: disabling removes the Google TV ambient screensaver.
- Browser lag is not caused by any of these (see research 10).

## Proposed procedure
One package at a time: snapshot -> `Set-TvPackageState.ps1 -Approved` -> reboot-free check (home, settings, casting, voice, a streaming app) -> keep or `restore.ps1 -Id`.

## Applied 2026-12-04 (user-approved, one at a time, journaled)
| Change id | Package | Why |
|---|---|---|
| b891b3fc | com.amazon.amazonvideo.livingroom | Prime Video, not used |
| b8ce29b6 | com.google.android.youtube.tvmusic | YouTube Music, not used |
| 130e1c61 | com.tcl.channelplus | TCL free channels, not used |
After each: launcher still resumed on HomeActivity, no fatal log entries, launcher/systemui/katniss/mediashell still running. Roll back with `pwsh scripts/recovery/restore.ps1 -Id <id>` (or `-All`). User still needs to check casting, voice, home screen rows.

### Tier 1 applied 2026-12-04 (user-approved, one at a time, journaled)
tv.samba.ssm.ui 5d4d5b50 · com.tcl.logkit 70c3dfd3 · com.tcl.esticker d8ee8dd0 · com.tcl.exhibit 26948c9f · com.tcl.factory.view 5061d3b2 · com.tcl.repairguide 9c050c9e · com.tcl.ocean.instructions 9f5a7676 · com.google.android.feedback 7238a0c5.
After each: launcher still on HomeActivity, no fatal log entries. Total disabled now: 11. Roll back with restore.ps1 -Id/-All.

## Private DNS applied 2026-12-04 (user-approved)
settings global private_dns_mode=hostname, private_dns_specifier=dns.adguard-dns.com. Journal ids 12745449 (specifier), 33d87084 (mode); rollback = settings delete global <key> via restore.ps1. Verified: PrivateDns true, validated addresses 94.140.15.15/94.140.14.14, network VALIDATED, example.com reachable.

Result of Private DNS on the lag: user reports the movie is still laggy with ad domains blocked (subjective; no sampler run). Page-ad-weight hypothesis weakened. Lag investigation shelved by user decision.
