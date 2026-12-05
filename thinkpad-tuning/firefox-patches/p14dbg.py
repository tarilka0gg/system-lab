import sys, os
p = os.path.join(sys.argv[1], "gfx/wr/webrender/src/renderer/composite.rs")
s = open(p).read()
a = """                } else if !inner.contains_box(&vis) {
                    return 11; // visible non-black content outside the video
                }"""
b = """                } else if !inner.contains_box(&vis) {
                    if std::env::var_os("MOZ_DBG_VSYNC").is_some() {
                        use std::sync::atomic::{AtomicUsize, Ordering};
                        static N: AtomicUsize = AtomicUsize::new(0);
                        if N.fetch_add(1, Ordering::Relaxed) % 120 == 0 {
                            let kind = match tile.surface {
                                CompositeTileSurface::Texture { .. } => "texture".to_string(),
                                CompositeTileSurface::Color { color } => format!("color {:?}", color),
                                CompositeTileSurface::ExternalSurface { .. } => "external".to_string(),
                            };
                            eprintln!("DBGELIG notblack tile {} opaque={} z={} video_z={} vis={:?} video={:?} ntiles={}",
                                      kind, tile.kind == TileKind::Opaque, tile.z_id.0, video_z, vis, dst_f,
                                      composite_state.tiles.len());
                        }
                    }
                    return 11; // visible non-black content outside the video
                }"""
if s.count(a) != 1: sys.exit("pattern")
open(p, "w").write(s.replace(a, b)); print("ok")
