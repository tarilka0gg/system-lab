# Firefox 160 patches (ThinkPad T480, Alpine/musl, X11 without compositor)

Goal: 1080p YouTube full screen on battery under 4 W by fixing Firefox code (no fps caps, no resolution drop).
Honest result: ~4.2 W on the Sintel test video (composited path, because the video has a watermark in the
letterbox); local clean video with the direct path: package 0.95 W vs 1.18 W.

Apply in this order on firefox-160.0 (Alpine aports source):

1. `02-…`, `03-…`, `04-…` (`.patch`). `01-…` was measured as a regression on X11 (+0.05 W DRAM) and dropped.
2. `05-15-combined-x11-zero-copy-and-power.patch` — everything after 04, generated from the dev tree and
   verified to reproduce it byte for byte:
   - 05: DMABuf / GPU wait changes (sync_file instead of GPU wait boosts)
   - 07–09: **zero-copy direct video on X11**: `DirectVideoX11` (VA-API VPP NV12→BGRX into a window-sized
     buffer, DRI3 `PixmapFromBuffers`, Present `PresentPixmap`) + a 24-bit window visual when the screen is
     not composited, so X *flips* the buffer instead of copying it
   - 10/11: batched audio demux/decode and joined decoded audio (fewer cross-thread wakeups)
   - 12/12b: mozjemalloc on musl
   - 13/13b: new-tab page preloaded only after the first new-tab request (~85–90 MiB less)
   - 14/15: direct present only when everything outside the video is verifiably black (coverage grid,
     12-frame hysteresis, one-time framebuffer readback per layout), so nothing around the video is erased
   - Debug output (DBGELIG / DBGDIRECT / DBGVSYNC / DBGPRESENT) prints only with `MOZ_DBG_VSYNC` set.

`p10.py` … `p15b.py` are the individual patch scripts behind parts 10–15 (they edit a tree in place).
`07-x11-direct-video-vaputsurface.patch.wip` is the abandoned first attempt (vaPutSurface is unimplemented in iHD).

Upstream: Mozilla takes changes through Phabricator, not GitHub pull requests; nothing here has been submitted.
