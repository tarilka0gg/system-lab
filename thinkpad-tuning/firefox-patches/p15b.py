import sys, os
p = os.path.join(sys.argv[1], "gfx/wr/webrender/src/renderer/composite.rs")
s = open(p).read()
a = """                } else if !inner.contains_box(&vis) &&
                          tile.kind == TileKind::Opaque && tile.z_id.0 > video_z {
                    // Opaque rasterized content behind the video: may well be
                    // black (letterbox); verified from pixels below."""
b = """                } else if !inner.contains_box(&vis) &&
                          !(tile.z_id.0 < video_z && vis.intersects(&dst_f)) {
                    // Rasterized content outside the video (letterbox, hidden
                    // overlays): whether it is black is verified from the
                    // composited pixels below. Tiles on top of the video are
                    // rejected further down."""
if s.count(a) != 1: sys.exit("pattern")
s = s.replace(a, b)
open(p, "w").write(s); print("ok")
