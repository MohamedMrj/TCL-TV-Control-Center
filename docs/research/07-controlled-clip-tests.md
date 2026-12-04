# Controlled clip tests (2026-12-04 00:51-01:02)
Clip: Big Buck Bunny 1080p H.264, 10 s, ~300 frames, ~24 Mbps (test-videos.co.uk; SHA256 5B603EC1...453BC). Served from the PC through `adb reverse tcp:8099` on localhost (scripts/benchmarking/lan-test-server.js; bound to 127.0.0.1, accepts only localhost, exits on timer, tunnel removed afterwards). A first attempt over the LAN failed because the Windows firewall (profile: Public) blocks inbound traffic from the TV; no firewall change was made.
Debug note: two earlier attempts were invalid (my server compared the URL including ?query -> 404; autoplay blocked inside a wrapper page).

## Results (TV Bro, WebView 158, direct media URL)
| Test | Video present rate | Drop-frame logs | Browser UI p99 | CPU idle |
|---|---|---|---|---|
| Movie page (TCL browser / TV Bro), 1920x800 | ~2.5/s | 927-2,277 | 1,150-1,750 ms | ~200% of 400 |
| Plain clip, internet server | ~11-12/s | 3 | 150 ms | ~300% |
| Plain clip, local tunnel | ~11-12/s (~300 frames in ~25 s) | 4 | 97-150 ms | ~280-300% |
- Same rate from internet and local source -> not network delivery. Tunnel/adbd overhead is a small unquantified caveat.
- Plain clip plays at ~40% of real time even with no page around it -> **the WebView video path itself is slow for 1080p on this TV**; the movie page is much worse (~10%) and additionally collapses the UI (p99 >1 s) -> **the page adds a second, separate problem** (UI starvation), not seen with the plain clip.
- UI exercised with remote keys during the plain clip: smooth (uiFPS up to 27-33 during key presses).

## Native player
- TCL Media Center (`com.tcl.ui_mediaCenter` VideoPlayerActivity) opened the same clip from /sdcard/Download. It does not use Android MediaCodec, so no frame-rate measurement; **smoothness is a user observation only** (pending). Test file deleted from the TV afterwards.
- `com.tcl.browser` also exposes `PlayWebVideoActivity` (native web-video player) - worth investigating.

## Confidence
Medium-high that WebView video presentation is the platform limit for 1080p; medium that the movie page adds extra load. One TV, few runs.
