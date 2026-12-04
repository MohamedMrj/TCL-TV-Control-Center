# 10 – Movie run thread/memory analysis (session 2, 2026-12-04)

Source: `data/benchmarks/movie-bitrate-20261204-010815.csv` (15 samples, ~5 s apart, TCL browser, movie ~5 Mbps), compared with `bitrate-ladder-20261204-010408.csv` (plain clips).

## Measured
| Metric | Movie run | Plain-clip ladder |
|---|---|---|
| MemAvailable | 384–518 MB (falls over the run) | 575–715 MB |
| Swap free (of ~650 MB) | 175 -> 61 MB (about 90% used) | not exhausted |
| pswpout delta over run | 35,535 pages (~139 MB written to swap) | 79 |
| allocstall delta | 31 | 0 |
| kswapd0 | seen at 27–33% of a core | not in top |
| Frame p99 (fg_p99_ms) | 350 -> 1700 ms, rising as swap fills | smooth |

Web page processes (WebView ThreadPoolForeground / CookieMonster / GoogleApiHandler threads) are busy in the movie run: page scripts + network work, absent in clip runs.

## Revision of earlier conclusion
CLAUDE.md said "RAM/swap exhaustion rejected (steady state)". That holds for the earlier runs and the plain clips, but **this run shows swap filling and kswapd active while frame times degrade**. So memory pressure is a plausible *contributing* cause: the heavy page (+ background apps, voice assistant) pushes the 1.7 GiB device into swap thrash, and the 32-bit WebView renderer then stalls. Correlation only (n=1 run, 15 samples); not proven causal.

## Revised hypothesis
Page weight (scripts/ads/overlays) -> memory growth -> swap exhaustion + kswapd CPU -> UI/video starvation. Page and memory pressure are linked, not alternatives.

## Next experiments
1. Re-run the movie with the sampler and a "before" baseline of free memory with nothing open (idle), to see how much the page itself adds.
2. Free memory before the test (close other apps; measure `dumpsys meminfo` top consumers) and see if lag onset moves.
3. Same test with ad-blocking (TV Bro) / direct embedded player to shrink page footprint.
4. Only then consider disabling background packages (needs per-package analysis; user has approved disabling in principle, protected list still enforced).
