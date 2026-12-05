#!/usr/bin/env python3
# Patch 12: let mozjemalloc build on musl (libc declares malloc & co. without noexcept).
import sys, os, shutil
p = os.path.join(sys.argv[1], "memory/build/malloc_decls.h")
s = open(p).read()
old = """// Bionic and OS X don't seem to care about `throw()`ness.
#  if defined(ANDROID) || defined(XP_DARWIN)
"""
new = """// Bionic, OS X and musl don't seem to care about `throw()`ness.
#  if defined(__linux__) && !defined(ANDROID)
#    include <stdlib.h>  // Defines __GLIBC__ on glibc.
#  endif
#  if defined(ANDROID) || defined(XP_DARWIN) || \\
      (defined(__linux__) && !defined(__GLIBC__))
"""
if s.count(old) != 1: sys.exit("pattern")
if not os.path.exists(p + ".orig12"): shutil.copy(p, p + ".orig12")
open(p, "w").write(s.replace(old, new)); print("ok")
