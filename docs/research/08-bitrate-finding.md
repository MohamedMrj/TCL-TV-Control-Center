# Bitrate finding (2026-12-04 ~01:02-01:07)
Raw (gitignored): data/benchmarks/bitrate-ladder-*.{csv,logcat.txt}

## User observation (subjective)
TCL native player (com.tcl.ui_mediaCenter) playing the 24 Mbps 1080p clip from local storage: "laggy, low fps".

## Vendor codec data (read-only, /vendor/etc/media_codecs_performance_4k_11_rtd6748.xml)
- Realtek HW AVC decoder `measured-frame-rate-1920x1080` = 120 fps; HEVC 1080p 357 fps, 4K 60; VP9 1080p 312 fps. Software `c2.android.avc.decoder` 1080p = 8-9 fps.
- Realtek decoder advertises `tunneled-playback` and `low-latency`. (Hypothesis, unverified: native apps such as Netflix/YouTube use tunneled playback.)
- CPU is fixed by the vendor at 1066 MHz (A55) / 1200 MHz (A75), governor `performance`; cpuinfo_max == current -> a design ceiling, not throttling. Not modifiable without root (and out of scope).

## Bitrate ladder (TV Bro, WebView 158, same 1080p Big Buck Bunny, local tunnel)
| Clip | ~Bitrate | Frames presented | Rate | Drop logs | Browser UI p99 |
|---|---|---|---|---|---|
| 1MB | 0.8 Mbps | ~540 in ~9 s | ~60 fps | 6 | <=250 ms |
| 5MB | 4 Mbps | ~535 in ~9 s | ~59 fps | 10 | <=250 ms |
| 10MB | 8 Mbps | ~538 in ~9 s | ~60 fps | 7 | <=250 ms |
| 30MB (earlier) | 24 Mbps | ~296 in ~25 s | ~11-12 fps | 3-4 | 97-150 ms |
(frame rate/duration of the source clips not independently verified; rates are what the decoder output.)

## Conclusion (confidence: medium-high for clips, unknown for the movie)
- WebView + the Realtek hardware decoder handle 1080p (even 60 fps) smoothly up to ~8 Mbps. A ~24 Mbps stream plays at ~40% speed in WebView AND is choppy in TCL's native player -> the limit is stream bitrate/bandwidth through the decoder/system, not WebView, not the browser app, not CPU/RAM.
- The movie page ran at ~10% speed with UI collapse. Its real stream bitrate is UNKNOWN: sampler now records eth0/wlan0 RX bytes, so the next movie run reveals the actual bitrate. If it is >~15 Mbps, high bitrate explains it; if it is <10 Mbps, the page (player/ads/overlays) is the cause.
- Not yet explained: why UI collapse (p99 >1 s) happens on the movie page but not on the plain 24 Mbps clip.
