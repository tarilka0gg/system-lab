// gestured - minimal touchpad swipe gesture daemon (replacement for the Python
// libinput-gestures). Reads ~/.config/libinput-gestures.conf lines of the form
//   gesture swipe <left|right|up|down> <fingers> <command...>
// and runs the command with /bin/sh when a matching swipe ends.
// Build: cc -O2 -o gestured gestured.c $(pkg-config --cflags --libs libinput libudev)
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <libinput.h>
#include <libudev.h>
#include <math.h>
#include <poll.h>
#include <signal.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

extern char** environ;

enum { LEFT, RIGHT, UP, DOWN, NDIR };
static const char* kDirs[NDIR] = {"left", "right", "up", "down"};
#define MAXF 5
static char* gCmd[NDIR][MAXF + 1];  // [direction][fingers]

static const double kThreshold = 40.0;  // unaccelerated units the swipe must travel

static void load_config(void) {
  char path[512];
  const char* home = getenv("HOME");
  snprintf(path, sizeof path, "%s/.config/libinput-gestures.conf",
           home ? home : ".");
  FILE* f = fopen(path, "r");
  if (!f) {
    perror(path);
    exit(1);
  }
  char line[1024];
  while (fgets(line, sizeof line, f)) {
    char type[16], dir[16];
    int fingers, off = 0;
    if (line[0] == '#' ||
        sscanf(line, " gesture %15s %15s %d %n", type, dir, &fingers, &off) != 3 ||
        strcmp(type, "swipe") || fingers < 1 || fingers > MAXF || !off) {
      continue;
    }
    line[strcspn(line, "\n")] = 0;
    for (int d = 0; d < NDIR; d++) {
      if (!strcmp(dir, kDirs[d])) {
        free(gCmd[d][fingers]);
        gCmd[d][fingers] = strdup(line + off);
      }
    }
  }
  fclose(f);
}

static void run(const char* cmd) {
  pid_t pid;
  char* argv[] = {"sh", "-c", (char*)cmd, NULL};
  posix_spawn(&pid, "/bin/sh", NULL, NULL, argv, environ);
}

static int open_restricted(const char* path, int flags, void* data) {
  (void)data;
  int fd = open(path, flags | O_CLOEXEC);
  return fd < 0 ? -errno : fd;
}
static void close_restricted(int fd, void* data) {
  (void)data;
  close(fd);
}
static const struct libinput_interface kIface = {open_restricted,
                                                 close_restricted};

int main(void) {
  signal(SIGCHLD, SIG_IGN);  // spawned commands are reaped automatically
  load_config();

  // Path backend with only the touchpad(s): keyboard/trackpoint events never
  // reach this process.
  struct libinput* li = libinput_path_create_context(&kIface, NULL);
  struct udev* udev = udev_new();
  struct udev_enumerate* en = udev_enumerate_new(udev);
  udev_enumerate_add_match_subsystem(en, "input");
  udev_enumerate_add_match_property(en, "ID_INPUT_TOUCHPAD", "1");
  udev_enumerate_scan_devices(en);
  int added = 0;
  struct udev_list_entry* e;
  udev_list_entry_foreach(e, udev_enumerate_get_list_entry(en)) {
    struct udev_device* d =
        udev_device_new_from_syspath(udev, udev_list_entry_get_name(e));
    const char* node = d ? udev_device_get_devnode(d) : NULL;
    if (node && strstr(node, "/event") && libinput_path_add_device(li, node)) {
      added++;
    }
    if (d) udev_device_unref(d);
  }
  udev_enumerate_unref(en);
  udev_unref(udev);
  if (!li || !added) {
    fprintf(stderr, "gestured: no touchpad found\n");
    return 1;
  }

  double dx = 0, dy = 0;
  struct pollfd pfd = {libinput_get_fd(li), POLLIN, 0};
  for (;;) {
    if (poll(&pfd, 1, -1) < 0) {
      if (errno == EINTR) continue;
      return 1;
    }
    libinput_dispatch(li);
    struct libinput_event* ev;
    while ((ev = libinput_get_event(li))) {
      switch (libinput_event_get_type(ev)) {
        case LIBINPUT_EVENT_GESTURE_SWIPE_BEGIN:
          dx = dy = 0;
          break;
        case LIBINPUT_EVENT_GESTURE_SWIPE_UPDATE: {
          struct libinput_event_gesture* g = libinput_event_get_gesture_event(ev);
          dx += libinput_event_gesture_get_dx_unaccelerated(g);
          dy += libinput_event_gesture_get_dy_unaccelerated(g);
          break;
        }
        case LIBINPUT_EVENT_GESTURE_SWIPE_END: {
          struct libinput_event_gesture* g = libinput_event_get_gesture_event(ev);
          int n = libinput_event_gesture_get_finger_count(g);
          if (libinput_event_gesture_get_cancelled(g) || n < 1 || n > MAXF ||
              hypot(dx, dy) < kThreshold) {
            break;
          }
          int d = fabs(dx) > fabs(dy) ? (dx < 0 ? LEFT : RIGHT)
                                      : (dy < 0 ? UP : DOWN);
          if (gCmd[d][n]) run(gCmd[d][n]);
          break;
        }
        default:
          break;
      }
      libinput_event_destroy(ev);
    }
  }
}
