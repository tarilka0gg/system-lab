#!/bin/sh
# Called from udev on every ACAD change. udev must not run long jobs, and a
# loose plug fires several events in a row, so: detach (done by the udev rule
# via setsid -f), take a lock so only one run happens at a time, let the plug
# settle, then apply the mode for the AC state as it is NOW (not as the event
# claimed). Events that arrive while a run holds the lock are dropped; the
# running instance re-checks the state at the end and applies it again if the
# plug changed meanwhile.
LOCK=/run/battery-powersave.lock
LOG=/var/log/battery-powersave.log
AC=/sys/class/power_supply/ACAD/online

exec 9>"$LOCK"
flock -n 9 || exit 0

applied=""
while :; do
    sleep 2
    state=$(cat "$AC" 2>/dev/null)
    [ "$state" = "$applied" ] && break
    if [ "$state" = "0" ]; then
        echo "$(date '+%F %T') AC off -> battery mode" >> "$LOG"
        /usr/local/bin/battery-powersave-on.sh >/dev/null 2>&1
    elif [ "$state" = "1" ]; then
        echo "$(date '+%F %T') AC on -> performance mode" >> "$LOG"
        /usr/local/bin/battery-powersave-off.sh >/dev/null 2>&1
    else
        break
    fi
    applied=$state
done
