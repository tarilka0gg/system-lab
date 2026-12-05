import sys, os
p = os.path.join(sys.argv[1], "browser/components/tabbrowser/NewTabPagePreloading.sys.mjs")
s = open(p).read()
a = """  removePreloadedBrowser(window) {
    let browser = this.getPreloadedBrowser(window);
"""
b = """  removePreloadedBrowser(window) {
    // Not a new tab request: keep the flag as it was.
    let requested = this.newTabRequested;
    let browser = this.getPreloadedBrowser(window);
    this.newTabRequested = requested;
"""
if s.count(a) != 1: sys.exit("pattern")
open(p, "w").write(s.replace(a, b)); print("ok")
