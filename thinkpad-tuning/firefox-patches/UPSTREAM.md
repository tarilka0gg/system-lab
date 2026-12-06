# Submitting the Firefox patches upstream

Mozilla takes changes through **Bugzilla** (bugs) and **Phabricator** (code review), not GitHub. Both need a
Mozilla account (bugzilla.mozilla.org; Phabricator logs in with it). Submission has to be done from that account.

## Steps

1. Create a Bugzilla account; log in to phabricator.services.mozilla.com with it once.
2. Get mozilla-central (`git clone https://github.com/mozilla-firefox/firefox`), `./mach bootstrap`,
   install `moz-phab` (`pipx install MozPhab`), run `moz-phab install-certificate`.
3. These patches are against Firefox 160 (Alpine source); each piece must be rebased onto mozilla-central
   and built/tested there first.
4. File the bug (texts below), then one commit per piece with the message `Bug NNNNNN - <summary>. r=?`
   and `moz-phab submit`.

## Pieces, most upstreamable first

### 1. mozjemalloc on musl (memory/build) — small, clear fix — READY
- **Component:** Core :: Memory Allocator
- **Title:** mozjemalloc does not build on musl: throw() mismatch in malloc_decls.h
- **Patch:** `00-mozjemalloc-musl-nothrow.patch` (commit message included; 3 changed lines). Replace
  `Bug NNNNNNN` with the bug number; `moz-phab submit` will suggest reviewers.
- **Text:** On musl libc (e.g. Alpine), building with `--enable-jemalloc` fails in every file that includes
  both `<stdlib.h>` and `memory/build/malloc_decls.h`: "exception specification in declaration does not match
  previous declaration" (malloc_decls.h:54-61, free/memalign/posix_memalign/aligned_alloc/valloc/
  malloc_usable_size). musl declares these without `throw()`, like Bionic and OS X, so distributions build
  with `--disable-jemalloc`. The patch treats Linux without `__GLIBC__` like those platforms. Tested on
  mozilla-central 3b9fb2f9da7a (2026-12-05), Alpine musl 1.2.6, clang 22: fails before, full build succeeds
  after; MOZ_MEMORY=1, the firefox binary exports jemalloc's malloc/free, headless render works.
  Measured on an i5-8350U playing 1080p video (Firefox 160 + this fix): madvise 68 → 6/s, munmap 172 → 2/s,
  page faults −77 %, IPIs to idle cores −48 % compared with musl's allocator; resident memory unchanged.
- **Not needed any more:** the glibc-only adaptive mutex part of p12 — current `Mutex_posix.cpp` already
  guards it with `__GLIBC__`.
- **Separate musl break (not ours):** libwebrtc `platform_thread_types.cc` "redefinition of 'prctl_mm_map'";
  Alpine's `musl-no-linux-prctl.patch` fixes it (used locally only for the test build).
- **Source:** p12.py, p12b.py (Firefox 160 version).

### 2. 24-bit window visual on a non-composited X11 screen — small
- **Component:** Core :: Widget: Gtk
- **Title:** Use an opaque 24-bit visual for GL windows when the X11 screen has no compositor, so Present can flip
- **Text:** Without a compositing manager, a 32-bit ARGB window forces the X server to copy every frame;
  with a 24-bit visual (matching the root window) Present can flip buffers. The patch selects the opaque
  visual in `GLContextEGL::FindVisual` and a 24 bpp WebRender config when `nsWindowX11` sees no compositor.
  Measured: X render engine use during video 0 % with flips.
- **Source:** part of 05-15 combined patch (GLContextEGL.h, GLContextProviderEGL.cpp, nsWindowX11.cpp).

### 3. Batched audio demux/decode — medium
- **Component:** Core :: Audio/Video: Playback
- **Title:** Batch compressed audio samples to the (remote) decoder and join decoded output to reduce wakeups
- **Text:** For remote audio decoders, MediaFormatReader sends one 20 ms sample per round trip. Batching up
  to 8 buffered samples (`media.audio.decode-batch-size`, `MediaSourceTrackDemuxer::DoGetSamples` returning
  up to N buffered samples) and joining contiguous decoded AudioData cut thread context switches during
  YouTube playback from 3238/s to 2582/s and CPU from 31 % to 25 % on an i5-8350U.
- **Source:** p10.py, p11.py.

### 4. Zero-copy direct video on X11 (DirectVideoX11) — large, needs design discussion
- **Component:** Core :: Graphics: WebRender
- **Title:** RFC: zero-copy fullscreen video on X11 via VA-API VPP + DRI3 + Present
- **Text:** On X11 without a compositor, when a single VA-API decoded video covers the window and everything
  else visible is black, frames can bypass WebRender compositing: VA-API VPP converts NV12 into a
  window-sized BGRX buffer, which is imported with DRI3 `PixmapFromBuffers` and shown with `PresentPixmap`
  (flipped with the 24-bit visual from piece 2). Eligibility is checked in the renderer (single external
  surface, nothing non-black outside it, verified once per layout from a framebuffer readback,
  12-frame hysteresis). Local 1080p video: package power 0.95 W vs 1.18 W. Patch is a working prototype
  (≈670 new lines plus renderer hooks); asking whether this direction is wanted for X11 before polishing.
- **Source:** 05-15 combined patch (DirectVideoX11.*, RenderCompositor*, renderer/composite.rs, mod.rs, init.rs);
  remove the MOZ_DBG_VSYNC debug output first.

### 5. Preload the new-tab page only after the first new-tab request — behaviour change
- **Component:** Firefox :: New Tab Page
- **Title:** Don't preload about:newtab until the user has opened a new tab once in the session
- **Text:** The preloaded new-tab browser and its content process (~85–90 MiB PSS) exist even in sessions
  that never open a new tab. Deferring the preload until the first new-tab request removes that cost; later
  new tabs are still preloaded. Probably wants a pref and a telemetry check.
- **Source:** p13.py, p13b.py.

Not for upstream: 01 (regression on X11), 07 WIP (vaPutSurface is unimplemented in iHD), debug instrumentation.
