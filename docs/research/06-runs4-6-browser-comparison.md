# Runs 4-6: thread data, TV Bro control, neutral clip (2026-12-04 00:38-00:49)
Raw (gitignored): data/benchmarks/{tclbrowser-threads,tvbro-same-movie,tvbro-direct-mp4}-*.{csv,logcat.txt}

## Run 4 - TCL browser, movie page, 240 s
- Lag present from the start of sampling (no onset). UI ~1.7 fps (p99 1.6-1.75 s), video present rate ~2.5/s (avg per 10 s window 2.0-3.0), 2,277 drop-frame lines. RAM avail 424-514 MB, swap flat, ~2 of 4 cores idle-ish (idle 155-250%).
- Busiest threads (avg % of ONE core when in top-10): katniss AudioInputProcessor 31.8; webview CrRendererMain 9.7; browser GoogleApiHandle 7.0; VizWebView 5.6; RenderThread 2.2. **No browser/renderer/UI thread is near 100%** -> not CPU-bound; page JS main thread not hot.
## Run 5 - TV Bro (com.phlox.tvwebbrowser), same movie, ~170 s
- Same as run 4: UI ~1.3-1.8 fps (p99 ~1.65 s), video ~2.5/s, 1,706 drop-frame lines, same decoder (OMX.realtek.video.decoder), same stream H.264 1920x800.
- Both browsers use the same Android System WebView 158 (renderer process `webview:sandboxed_process0` in both). **Browser app choice made no difference.**
## Stream/decoder facts (logcat configure)
- Identical in runs 3, 4, 5: video/avc 1920x800, max 1920x1080, SDR, HW decoder. A short 4 s burst in run 3 ran at 21-24/s with the same configuration -> decoder hardware can do it.
## Display facts
- Panel 3840x2160@60, **UI override already 1920x1080** (wm size) -> 4K UI compositing rejected. GPU is PowerVR. SurfaceFlinger "HWC missed frame count: 31250" (since boot).
## Run 6 - neutral clip, direct URL in TV Bro (test-videos.co.uk Big Buck Bunny 1080p H.264, 10 s, ~24 Mbps)
- Drop frames: 3. System CPU mostly idle (idle 290-345%). Decoder presented ~296 frames total (~300-frame clip) but at ~11-12 frames/s, i.e. it took ~25 s for a 10 s clip.
- **Confounded / inconclusive**: slow delivery from the third-party server (~29 MB in ~25 s = ~9 Mbps) could explain slow playback; UI was not exercised (page static, 0 UI frames) so UI lag could not be tested. Do not treat as proof either way. Clip frame rate not verified.

## Conclusions so far (confidence)
- Rejected: software decode (high), RAM/swap exhaustion during steady lag (high), all-core CPU saturation (high), network on the movie page (medium: wired, but server speed unmeasured), browser-app-specific (high: two apps identical), stream format (medium).
- Standing finding unrelated to the lag: voice-assistant audio thread uses ~30% of a core continuously.
- Unresolved: why UI and video present at ~2 fps together with idle CPU on the movie page. Candidates: page-specific rendering (player/ads/overlays, CSS) vs platform WebView/GPU path. Needs a **controlled local test**: serve the same clip from the PC on the LAN (removes internet speed), and exercise the UI (cursor) during playback.
