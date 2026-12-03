# Initial audit findings (2026-12-04)
Raw data: `data/snapshots/audit-20261204-000020/` (gitignored). Script: `scripts/diagnostics/audit.ps1` (read-only).

## Verified (measured on device)
| Item | Value |
|---|---|
| Manufacturer / brand | TCL |
| Reported model | "Smart TV Pro" (product G10_4K_GB). **User-stated 85C61B NOT confirmed by device** |
| Serial | 4C04902905D086000 (matches mDNS record at 192.168.1.209) |
| OS | Android 12 (API 31), Google TV (ro.tcl.product_type=GTV), security patch 2025-12-05 |
| Build | STT2.230203.001 (incremental AS50), built 2026-04-02, user/release-keys |
| Kernel | Linux 5.4.284, armv8l (**32-bit userspace**, ABI armeabi-v7a) |
| SoC | Realtek rtd6748 (board G10) |
| CPU | 4 cores: 2x Cortex-A55 (0xd05) + 2x Cortex-A75 (0xd0a) |
| RAM | **MemTotal 1,807,396 kB (~1.7 GiB)**, CMA 770 MB reserved (likely video/display buffers) |
| Swap | 665,596 kB total, ~82% used at first sample, ~77% later (/proc/swaps blocked) |
| Storage | /data 22G, 4.2G used (20%). System partitions 100% (read-only, normal) |
| WebView | com.google.android.webview 158.0.8127.46 (current; multiprocess on) |
| Launcher | com.google.android.apps.tv.launcherx (stock Google TV) |
| Thermal | thermalservice: status 0, HAL not ready, no temperatures exposed -> **temps unavailable** |
| Codec info | `dumpsys media.codec` unavailable; decoder capability still to be discovered another way |

## User-installed packages (all preserved)
org.smarttube.stable (SmartTube), com.phlox.tvwebbrowser (TV Bro 3.1.1), se.svt.android.svtplay, com.tcl.browser (TCL browser 8.25.045 - the "other browser"), com.adguard.android, com.esaba.downloader, com.valvesoftware.steamlink. No packages are currently disabled.

## Swap/memory evidence (idle-ish, YouTube was foreground)
- MemAvailable ~668 MB stable over 20 s; SwapFree stable ~152 MB.
- /proc/vmstat since boot (uptime ~1h15m): pswpin 367,670; pswpout 772,887; pgmajfault 395,773; allocstall_normal 273, allocstall_movable 161.
- That is heavy swap churn for a 75-minute uptime. Swap is persistently near-full.
- loadavg ~25 while CPU ~83% idle: probably tasks stuck in uninterruptible sleep (I/O / swap) rather than CPU work. **Not yet proven** - needs sampling during browser playback.

## Hypotheses (not conclusions)
1. **RAM/swap pressure (leading candidate)**: 1.7 GiB total with Google TV + GMS + TCL services leaves little headroom; a browser renderer decoding video pushes the system into swap thrash, matching "whole TV slows, cursor lags". Netflix/YouTube use lean native apps and hardware decode paths.
2. Software decode fallback in WebView for certain codecs (VP9/HEVC/AV1?) - untested.
3. Ad/script load in the page - untested; compare ad-blocked vs. not.
4. Network - untested; unlikely given only playback triggers it.
Rejected so far: none. Thermal: cannot be measured.

## Next steps
- Baseline sampler script (meminfo, vmstat deltas, top, dumpsys meminfo for browser, gfxinfo) to run during user-driven playback (needs user at TV).
- Codec discovery via `dumpsys media.player`/`cmd media_session`/logcat during playback.
- Package analysis for resource-heavy preinstalled services (e.g. com.google.android.katniss:interactor used 36% CPU in one sample) - analysis only, no disabling yet.
