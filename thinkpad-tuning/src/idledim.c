// idledim - dim the backlight when X reports the user idle, restore it on activity.
// No polling: listens for XScreenSaver extension events. The screen-saver timeout
// (xset s T 0) is the dim time; DPMS (xset dpms 0 0 T2) turns the panel off later.
// An invisible InputOnly window is registered as the saver, so X does not blank.
// Build: cc -O2 -o idledim idledim.c -lX11 -lXss
#include <X11/Xlib.h>
#include <X11/extensions/scrnsaver.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

#define BL "/sys/class/backlight/intel_backlight/brightness"
static int saved = -1, dimmed = -1;

static int rd(void) { int v = -1; FILE* f = fopen(BL, "r"); if (f) { if (fscanf(f, "%d", &v) != 1) v = -1; fclose(f); } return v; }
static void wr(int v) { FILE* f = fopen(BL, "w"); if (f) { fprintf(f, "%d\n", v); fclose(f); } }

static void dim(void) {
  int cur = rd();
  if (cur <= 0) return;
  saved = cur;
  dimmed = cur / 4 > 1 ? cur / 4 : 1;   // a quarter of the current level, at least 1
  if (dimmed < cur) wr(dimmed);
}
static void restore(void) {
  // only if nobody changed the brightness while dimmed
  if (saved > 0 && rd() == dimmed) wr(saved);
  saved = dimmed = -1;
}
static void on_term(int s) { (void)s; restore(); _exit(0); }

int main(void) {
  Display* d = XOpenDisplay(NULL);
  if (!d) { fprintf(stderr, "idledim: no display\n"); return 1; }
  int ev, er;
  if (!XScreenSaverQueryExtension(d, &ev, &er)) { fprintf(stderr, "idledim: no MIT-SCREEN-SAVER\n"); return 1; }
  signal(SIGTERM, on_term); signal(SIGINT, on_term); signal(SIGHUP, on_term);
  Window root = DefaultRootWindow(d);
  int s = DefaultScreen(d);
  XSetWindowAttributes a = {0};
  XScreenSaverSetAttributes(d, root, 0, 0, DisplayWidth(d, s), DisplayHeight(d, s), 0, 0,
                            InputOnly, CopyFromParent, 0, &a);
  XScreenSaverSelectInput(d, root, ScreenSaverNotifyMask);
  for (;;) {
    XEvent e;
    XNextEvent(d, &e);
    if (e.type == ev + ScreenSaverNotify) {
      XScreenSaverNotifyEvent* n = (XScreenSaverNotifyEvent*)&e;
      if (n->state == ScreenSaverOn) dim();
      else if (n->state == ScreenSaverOff) restore();
    }
  }
}
