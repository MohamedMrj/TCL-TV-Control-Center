# Run 3 - lag reproduced and instrumented (2026-12-04 00:30:21-00:33:02)
Raw (gitignored): data/benchmarks/tclbrowser-lag-20261204-003021.{csv,logcat.txt}
Browser: com.tcl.browser (user calls it "BrowseHere"). Movie "Brave", 1080p WEB-DL, topcinemaa. User-reported lag start ~00:31:33 (+72 s). Single run.

## Measured
- **Lag onset matches data**: browser UI frame p99 rose 61 -> 125 -> 250 -> 1,150 ms between 00:31:22 and 00:31:58; missed vsync 10 -> 118.
- **UI frame production collapsed**: ~300 frames/5 s (~60 fps) before 00:31:22; after, +8-10 frames/5 s (~1.6 fps). Frames taking ~0.5-1 s each = the "extremely slow cursor".
- **Video presentation collapsed at the same time**: MediaCodec render-output rate (`ROB:N/s`) was 21-24/s for a short first clip (00:30:58-00:31:02) and **~2.5/s (avg, max 5) for the main stream from 00:31:25 to the end**; 927 "drop frame" log lines.
- **Hardware decoder was in use** both times: `cr_MediaCodecBridge: create MediaCodec video decoder, mime video/avc, decoder name OMX.realtek.video.decoder`. Software decode is NOT the cause for this stream. Decoder log also shows `ACodec setPortMode on output to DynamicANWBuffer failed` (non-fatal; meaning unknown).
- Chromium logged `WebView overlays are enabled!` (video via overlay).
- CPU during lag: ~130-200% user + 10-50% sys of 400% (roughly 2 cores busy, ~200% idle). Not saturated. CPU freq 1066/1200 MHz (stayed constant; no evidence of throttling, but temps unavailable).
- RAM during lag: available 430-520 MB, swap free ~175-230 MB, **no swap-out and no reclaim stalls** (swap churn only during page load 00:30:50-00:31:05).
- No lmkd kills in log.
- Network: TV is on **wired Ethernet** (eth0, 192.168.1.209), Wi-Fi down. No VPN, proxy, or private DNS active (AdGuard app installed but not running). -> network and AdGuard ruled out as causes in this run.
- Standing background cost: `com.google.android.katniss:interactor` thread `AudioInputProcessor` ~27% of one core while idle (always-listening voice).

## Rejected / demoted by this run
- Software video decoding: rejected for this stream (HW decoder created).
- RAM/swap exhaustion during steady lag: rejected (memory comfortable, swap quiet). Swap burst at page load remains a minor contributor.
- CPU saturation (all cores): rejected; ~half the CPU capacity unused.
- Network / DNS filtering: unlikely (wired, clean path).
- Thermal throttling: not measurable (no temps); CPU frequencies steady.

## Open (leading hypotheses, not proven)
Both the UI and the video are starved simultaneously while CPU/RAM have headroom -> a shared bottleneck in the render path: GPU/compositor (1080p video overlay + WebView composition), or the app's UI/render thread stalling (WebView composites in the app's draw path), or a single hot thread (page JS/ads in the renderer process, ~1 core busy). Per-thread data needed.
Note: first clip rendered at 22-24 fps in the same app, so the pipeline can work; difference may be stream properties (resolution/bitrate/profile) or page activity after the main player starts.

## Next experiments (changing one variable each)
1. Same movie, same browser, **thread-level sampler** (now captured in top_threads).
2. Same movie in **TV Bro** (WebView-based) - does it show the same ROB/UI collapse?
3. Same movie at **720p** (if site offers) / a trailer from a neutral site at 1080p.
4. Media-player route: open the stream in VLC/mpv (needs approval to install; verified source).
