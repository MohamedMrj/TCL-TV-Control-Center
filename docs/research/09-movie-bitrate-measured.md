# Movie stream bitrate measured (2026-12-04 01:08-01:09)
Raw (gitignored): data/benchmarks/movie-bitrate-20261204-010815.{csv,logcat.txt}. Browser: com.tcl.browser, movie "Brave" 1080p WEB-DL (topcinemaa). Short run (71 s), single run.

## Measured
- Network RX on eth0: 46.3 MB in 71 s = **avg 5.2 Mbps** (median per-sample 4.9 Mbps; bursts up to 21.8 Mbps for one sample = segment fetches).
- Video: 1 decoder (OMX.realtek.video.decoder), 1920x800 H.264; presented at median 2 /s (max 5), 56 drop-frame logs.
- Browser UI: median ~1.9 fps, max p99 1,700 ms. CPU idle ~200% of 400, available RAM min 384 MB.

## Interpretation
- The movie's bitrate (~5 Mbps) is in the range where plain 1080p clips played at 60 fps in the same browser (4 and 8 Mbps tests). **Bitrate does NOT explain the movie lag.** The 24 Mbps slowness is a separate, real limit but not what the movie hits.
- Therefore the movie lag is most likely specific to the web page/player (scripts, ads, overlays, player skin, iframe layering, DRM-less HLS/MSE path) rather than the TV's decode ability. Confidence: medium (one short run; the page's behaviour is the remaining untested variable; no 720p comparison done).
- Caveat: avg RX may under-count if the player buffers ahead; sampling interval 5 s.

## Next experiments (one variable at a time)
1. Same movie, other quality (720p) if the site offers it.
2. Same movie page with ads/scripts reduced: TV Bro built-in ad block / disable JS-heavy elements; or DNS-level blocking (needs approval: AdGuard DNS on the TV only, e.g. Private DNS setting - reversible).
3. Different player route: open the underlying video/embedded player directly (iframe URL) in the browser; try `com.tcl.browser` PlayWebVideoActivity (native web-video player).
4. A different site with a plain HTML5 player at similar quality (authorized content) as control.
5. Thread data during the movie page: run with top_threads and compare RenderThread/VizWebView/CrRendererMain (data already in CSV; not yet analysed for this run).
