# Video decoders and available diagnostics (2026-12-04)
Source: `dumpsys media.player` (saved in data/snapshots/media-player-dump.txt, gitignored).

## Decoders present (measured from device capability list)
- Hardware (vendor Realtek, `OMX.realtek.video.decoder*`): H.264/AVC, HEVC, VP9, AV1, VP8, MPEG-2/4, H.263, Dolby Vision variants; `.secure` variants exist for DRM paths.
- Google software fallbacks also registered (`c2.android.*`): AVC, HEVC, VP8, VP9, MPEG-2/4, H.263. **No software AV1.**
- Presence in the list does NOT show which decoder a given browser picks. Needs logcat evidence during playback (sampler now captures MediaCodec/ACodec/CCodec/chromium tags).
- Realtek codec resource limits per SoC variant exist in /vendor/etc/codec_resource_*_rtd6748.xml (not yet analysed: concurrent-decoder limits could matter if a page runs several video elements/ads).

## Available / unavailable diagnostics
- Available: per-app frame stats (`dumpsys gfxinfo <pkg>`: janky %, p50/p90/p99, missed vsync), CPU frequencies (cpu0 little, cpu2 big), meminfo/vmstat, logcat.
- Unavailable (permission denied): thermal zone temperatures, /proc/swaps.
- Note: gfxinfo counters are cumulative since process start; sampler resets the foreground app's counters at first sight.

## Observation
- Earlier (idle-ish) TV Bro gfxinfo since process start: 3,359 frames, 11.2% janky, p90 44 ms, p99 73 ms. Not tied to video playback - context unknown.

## Open question
Run 1 did not reproduce the lag. Lag may depend on uptime/memory history, the specific movie page/ads, or the video codec/stream. Plan: capture a long run on the real problem page and note when lag starts.
