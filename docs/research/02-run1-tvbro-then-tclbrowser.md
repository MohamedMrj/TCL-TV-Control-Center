# Run 1 - TV Bro (10-150 s) then TCL browser (160-175 s), 175 s, 5 s samples
Raw: data/benchmarks/tvbro-movie-20261204-002040.csv (gitignored). Single run, no repeats -> LOW confidence.
Unknown: whether lag was felt, what site/video/codec/resolution was played. No frame-time or decoder data collected.

## Measured
- TV Bro phase: available RAM 465-671 MB (avg ~565); swap free min 124 MB; no OOM/low-memory evidence in this sampler.
- TV Bro WebView renderer (`webview:sandboxed_process0`) RES grew ~203 MB -> 298 MB over the run; TV Bro app process ~207 MB. Together ~0.5 GiB of a 1.7 GiB device.
- CPU: mostly 150-350% idle of 400%; **brief saturation** at ~40 s (18% idle) and ~105 s (83% idle) - not sustained.
- Swap: heavy burst at page load (out ~7,000 pages/s ~ 28 MB/s at ~15 s), smaller bursts at ~110-120 s (out ~1,400-1,850 pages/s while avail RAM dipped to 465 MB). Steady-state mostly page-in 50-450 pages/s.
- TCL browser start (160-175 s): swap out up to 6,172 pages/s, iowait 25-37%.
- `com.google.android.katniss:interactor` (Google assistant/voice) repeatedly used 17-40% of a core while the TV was otherwise idle.
- loadavg stays ~25-29 even when CPU is idle: constant offset -> not a useful signal on this kernel.

## Interpretation (not proven)
- No sustained CPU saturation and no RAM exhaustion seen in this run. Evidence for "memory pressure" is limited to bursts of swap I/O at page load and when available RAM dips.
- Cannot yet separate: software decode, GPU/compositor load, page scripts/ads, or the specific video's codec. Need decoder + frame stats during a run where lag actually occurs.

## Next run (needs user)
Play the problem movie until the lag is clearly present, tell me the time it started; add gfxinfo/SurfaceFlinger frame stats and codec logging to the sampler.
