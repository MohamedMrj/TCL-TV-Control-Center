# Run 2 - TCL browser (com.tcl.browser), lag reported by user (2026-12-04 ~00:26)
Raw: data/benchmarks/tvbro-movie-20261204-002607.csv (file label is misleading: foreground was com.tcl.browser the whole time, then launcher at ~146 s). Run with the OLD sampler (no logcat, no gfxinfo, no decoder data). Single run.
User reported the TV lagged; exact time/severity not recorded.

## Measured
- Page-load phase (0-40 s): available RAM fell 556 -> 336 MB; swap-out up to ~5,700 pages/s (~22 MB/s); one 5 s window with 137 direct-reclaim stalls; kswapd0 active; iowait up to 3%.
- Steady phase (45-140 s): available RAM 382-472 MB, swap free flat ~140-147 MB, swap-out ~0, allocation stalls ~0. **No swap thrash while the lag persisted.**
- CPU in steady phase: ~130-200% user + 20-48% sys of 400% (roughly 2 of 4 cores busy; 77-247% idle). Run 1 (TV Bro, no lag) was mostly 30-100% user. Different browser and page state, so indicative only.
- Renderer (`webview:sandboxed_process0`) RES ~265-279 MB; com.tcl.browser ~250 MB.
- `com.google.android.katniss:interactor` averaged ~28-32% of one core in both phases, in both runs, regardless of foreground app (single-instant `top` readings, noisy).
- Per-process `top` snapshots do not add up to the system-wide CPU figure (instantaneous, top-12 only) -> cannot attribute the ~2 busy cores to a specific process from this data.

## What this changes
- Swap/RAM pressure explains the page-load stutter at most; it does NOT explain lag during the steady playback phase. "Memory exhaustion" demoted from leading hypothesis.
- Remaining candidates for steady-state lag: software video decode or heavy JS/ads in the page keeping ~2 cores busy; compositor load. Not yet distinguishable.
- Confidence: low (one run, old instrumentation, no decoder/frame data).

## Needed
Re-run with the current sampler (logcat shows which decoder is initialised; gfxinfo gives jank/p99) on the lagging page, ideally in both browsers with the same movie.
