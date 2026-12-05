#!/usr/bin/env python3
# Patch 12 (part 2): adaptive pthread mutexes are glibc-only.
import sys, os, shutil
p = os.path.join(sys.argv[1], "memory/build/Mutex.h")
s = open(p).read()
old = "#elif defined(XP_LINUX) && !defined(ANDROID)\n"
new = "#elif defined(XP_LINUX) && !defined(ANDROID) && defined(__GLIBC__)\n"
if s.count(old) != 2: sys.exit(f"count {s.count(old)}")
if not os.path.exists(p + ".orig12"): shutil.copy(p, p + ".orig12")
open(p, "w").write(s.replace(old, new)); print("ok")
