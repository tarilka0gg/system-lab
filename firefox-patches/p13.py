#!/usr/bin/env python3
# Patch 13: preload about:newtab only once the user has opened a new tab this
# session. Saves the hidden privileged process (~70 MiB) plus whatever the page
# embeds (e.g. a remote games iframe in its own web process) for sessions that
# never open a new tab page.
import sys, os, shutil
p = os.path.join(sys.argv[1], "browser/components/tabbrowser/NewTabPagePreloading.sys.mjs")
s = open(p).read()
pairs = [
("""  get enabled() {
""",
"""  // Set once a new tab page has been requested in this session. Until then
  // nothing is preloaded: many sessions never open one.
  newTabRequested: false,

  get enabled() {
"""),
("""    if (
      !this.enabled ||
      window.gBrowser.preloadedBrowser ||
""",
"""    if (
      !this.enabled ||
      !this.newTabRequested ||
      window.gBrowser.preloadedBrowser ||
"""),
("""  getPreloadedBrowser(window) {
    if (!this.enabled) {
      return null;
    }
""",
"""  getPreloadedBrowser(window) {
    // Only called when a tab with the new tab URL opens.
    this.newTabRequested = true;
    if (!this.enabled) {
      return null;
    }
"""),
]
for a, b in pairs:
    if s.count(a) != 1: sys.exit("pattern: " + a[:50])
    s = s.replace(a, b)
if not os.path.exists(p + ".orig13"): shutil.copy(p, p + ".orig13")
open(p, "w").write(s); print("ok")
