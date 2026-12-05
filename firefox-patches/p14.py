#!/usr/bin/env python3
# Patch 14: direct video present only when everything outside the video is
# opaque black (the presented buffer is video + black), the window is fully
# covered, and after 12 consecutive eligible frames (no per-frame flip-flopping
# between the direct and the composited path = no blinking).
import sys, os, shutil
root = sys.argv[1]
W = os.path.join(root, "gfx/wr/webrender/src/renderer")

def edit(path, pairs):
    s = open(path).read()
    if not os.path.exists(path + ".orig14"):
        shutil.copy(path, path + ".orig14")
    for a, b in pairs:
        if s.count(a) != 1:
            sys.exit(f"{path}: count {s.count(a)} for {a[:70]!r}")
        s = s.replace(a, b)
    open(path, "w").write(s)

edit(os.path.join(W, "mod.rs"), [(
"    last_frame_direct: bool,\n",
"    last_frame_direct: bool,\n    /// Consecutive frames eligible for direct present (hysteresis).\n    direct_streak: u32,\n")])
edit(os.path.join(W, "init.rs"), [(
"        last_frame_direct: false,\n",
"        last_frame_direct: false,\n        direct_streak: 0,\n")])

edit(os.path.join(W, "composite.rs"), [
# counters array: room for the new reasons
("static COUNTS: [AtomicUsize; 12] = [const { AtomicUsize::new(0) }; 12];",
 "static COUNTS: [AtomicUsize; 16] = [const { AtomicUsize::new(0) }; 16];"),
("""                    eprintln!("DBGELIG ok={} notdraw/redraw={} 2video/alpha={} noid={} not8bit={} videoclean={} clipped={} novideo={} tiledirty={} infront={} presentfail={}",
                              v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8], v[9], v[10]);""",
 """                    eprintln!("DBGELIG ok={} notdraw/redraw={} 2video/alpha={} noid={} not8bit={} videoclean={} clipped={} novideo={} tiledirty={} infront={} presentfail={} notblack={} uncovered={} warmup={}",
                              v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8], v[9], v[10], v[11], v[12], v[13]);"""),
# streak reset on any real rejection (5 = no new video frame: neutral)
("""        let r = self.try_direct_present_impl(composite_state, device_size);
""",
 """        let r = self.try_direct_present_impl(composite_state, device_size);
        if r != 0 && r != 5 && r != 13 {
            self.direct_streak = 0;
        }
"""),
# non-video tiles: must be black outside the video; collect black rects
("""        let dst_f = dst.to_f32();
        for tile in &composite_state.tiles {
            if let CompositeTileSurface::ExternalSurface { .. } = tile.surface {
                continue;
            }
""",
 """        let dst_f = dst.to_f32();
        let fb = DeviceRect::from_size(device_size.to_f32());
        // The presented buffer holds the video on opaque black, so everything
        // else that is visible must be opaque black too.
        let inner = dst_f.inflate(2.0, 2.0);
        let mut black: Vec<DeviceRect> = Vec::new();
        for tile in &composite_state.tiles {
            if let CompositeTileSurface::ExternalSurface { .. } = tile.surface {
                continue;
            }
            let vis = composite_state
                .get_device_rect(&tile.local_rect, tile.transform_index)
                .intersection_unchecked(&tile.device_clip_rect)
                .intersection_unchecked(&fb);
            if !vis.is_empty() {
                let is_black = match tile.surface {
                    CompositeTileSurface::Color { color } =>
                        color.a >= 0.999 && color.r <= 1.0 / 255.0 &&
                        color.g <= 1.0 / 255.0 && color.b <= 1.0 / 255.0,
                    _ => false,
                };
                if is_black {
                    black.push(vis);
                } else if !inner.contains_box(&vis) {
                    return 11; // visible non-black content outside the video
                }
            }
"""),
# coverage + hysteresis before presenting
("""        match self.compositor_config.partial_present() {
            Some(compositor) => if compositor.try_present_external_surface(id, dst) { 0 } else { 10 },""",
 """        // Nothing may be left uncovered (it would show the clear colour).
        let step = 32.0;
        let mut y = 0.0;
        while y < fb.max.y {
            let mut x = 0.0;
            while x < fb.max.x {
                let p = DevicePoint::new((x + step * 0.5).min(fb.max.x - 1.0),
                                         (y + step * 0.5).min(fb.max.y - 1.0));
                if !dst_f.contains(p) && !black.iter().any(|r| r.contains(p)) {
                    return 12;
                }
                x += step;
            }
            y += step;
        }
        self.direct_streak = self.direct_streak.saturating_add(1);
        if self.direct_streak < 12 {
            return 13; // stay on the composited path until stable
        }
        match self.compositor_config.partial_present() {
            Some(compositor) => if compositor.try_present_external_surface(id, dst) { 0 } else { 10 },"""),
])
print("ok")
