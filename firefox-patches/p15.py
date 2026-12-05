#!/usr/bin/env python3
# Patch 15: direct present with rasterized (texture) tiles around the video:
# verify once, by reading back the last composited frame, that everything
# outside the video is black. Cached per layout signature, dropped as soon as a
# tile outside the video changes.
import sys, os, shutil
root = sys.argv[1]
W = os.path.join(root, "gfx/wr/webrender/src/renderer")

def edit(path, pairs):
    s = open(path).read()
    if not os.path.exists(path + ".orig15"):
        shutil.copy(path, path + ".orig15")
    for a, b in pairs:
        if s.count(a) != 1:
            sys.exit(f"{path}: count {s.count(a)} for {a[:70]!r}")
        s = s.replace(a, b)
    open(path, "w").write(s)

edit(os.path.join(W, "mod.rs"), [
("""    pub fn read_pixels_into(&mut self, rect: FramebufferIntRect, format: ImageFormat, output: &mut [u8]) {
""",
 """    /// True if every pixel of the just composited frame outside `video` is
    /// (nearly) black. Reads the whole frame once; only used when the layout
    /// around a video changes.
    pub(super) fn outside_is_black(&mut self, size: DeviceIntSize, video: DeviceIntRect) -> bool {
        let (w, h) = (size.width, size.height);
        if w <= 0 || h <= 0 {
            return false;
        }
        let mut px = vec![0u8; (w * h * 4) as usize];
        self.device.read_pixels_into(
            ReadTarget::Default,
            FramebufferIntRect::from_size(FramebufferIntSize::new(w, h)),
            ImageFormat::RGBA8,
            &mut px,
        );
        let flip = !self.device.surface_origin_is_top_left();
        let inner = video.inflate(2, 2);
        for fy in (0..h).step_by(2) {
            let y = if flip { h - 1 - fy } else { fy };
            for x in (0..w).step_by(2) {
                if inner.contains(DeviceIntPoint::new(x, y)) {
                    continue;
                }
                let i = ((fy * w + x) * 4) as usize;
                if px[i] > 3 || px[i + 1] > 3 || px[i + 2] > 3 {
                    return false;
                }
            }
        }
        true
    }

    pub fn read_pixels_into(&mut self, rect: FramebufferIntRect, format: ImageFormat, output: &mut [u8]) {
"""),
("    direct_streak: u32,\n",
 "    direct_streak: u32,\n"
 "    /// Direct present: verify after this composite that all pixels outside\n"
 "    /// this rect (the video) are black.\n"
 "    black_verify_pending: Option<DeviceIntRect>,\n"
 "    /// Result of that check for the layout `outside_sig` (None = unknown).\n"
 "    outside_black: Option<bool>,\n"
 "    outside_sig: u64,\n"),
("""        self.composite_frame(
            frame,
            device_size,
            results,
            present_mode,
        );
""",
 """        self.composite_frame(
            frame,
            device_size,
            results,
            present_mode,
        );

        if let Some(dst) = self.black_verify_pending.take() {
            if let Some(size) = device_size {
                let ok = self.outside_is_black(size, dst);
                if std::env::var_os("MOZ_DBG_VSYNC").is_some() {
                    eprintln!("DBGELIG black check video={:?} -> {}", dst, ok);
                }
                self.outside_black = Some(ok);
            }
        }
"""),
])
edit(os.path.join(W, "init.rs"), [(
"        direct_streak: 0,\n",
"        direct_streak: 0,\n        black_verify_pending: None,\n        outside_black: None,\n        outside_sig: 0,\n")])

edit(os.path.join(W, "composite.rs"), [
# a tile outside the video changed: the check result is stale
("""        if r != 0 && r != 5 && r != 13 {
            self.direct_streak = 0;
        }
""",
 """        if r != 0 && r != 5 && r != 13 {
            self.direct_streak = 0;
        }
        if r == 8 {
            self.outside_black = None;
        }
"""),
# texture tiles outside the video: remember, check later (drop the debug-only early return)
("""        let mut black: Vec<DeviceRect> = Vec::new();
""",
 """        let mut black: Vec<DeviceRect> = Vec::new();
        let mut needs_verify = false;
        let mut sig: u64 = 0xcbf2_9ce4_8422_2325;
        let mut mix = |v: f32| {
            sig = (sig ^ (v.to_bits() as u64)).wrapping_mul(0x100_0000_01b3);
        };
        for v in [dst_f.min.x, dst_f.min.y, dst_f.max.x, dst_f.max.y] {
            mix(v);
        }
"""),
("""                if is_black {
                    black.push(vis);
                } else if !inner.contains_box(&vis) {""",
 """                if is_black {
                    black.push(vis);
                } else if !inner.contains_box(&vis) &&
                          tile.kind == TileKind::Opaque && tile.z_id.0 > video_z {
                    // Opaque rasterized content behind the video: may well be
                    // black (letterbox); verified from pixels below.
                    needs_verify = true;
                    for v in [vis.min.x, vis.min.y, vis.max.x, vis.max.y, tile.z_id.0 as f32] {
                        mix(v);
                    }
                    black.push(vis);
                } else if !inner.contains_box(&vis) {"""),
("""        self.direct_streak = self.direct_streak.saturating_add(1);
        if self.direct_streak < 12 {""",
 """        if needs_verify {
            if self.outside_sig != sig {
                self.outside_sig = sig;
                self.outside_black = None;
            }
            match self.outside_black {
                Some(true) => {}
                Some(false) => return 11,
                None => {
                    // Composite normally this frame and check its pixels.
                    self.black_verify_pending = Some(dst);
                    return 13;
                }
            }
        }
        self.direct_streak = self.direct_streak.saturating_add(1);
        if self.direct_streak < 12 {"""),
])
print("ok")
