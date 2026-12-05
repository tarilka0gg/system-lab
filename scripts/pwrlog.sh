#!/bin/sh
# log whole-system draw from both batteries every 10 s while on battery
L=/root/power-baseline.csv; [ -f $L ] || echo "time,ac,bat0_w,bat1_w,total_w,brightness" > $L
while :; do
  ac=$(cat /sys/class/power_supply/AC/online)
  b0=$(cat /sys/class/power_supply/BAT0/power_now); b1=$(cat /sys/class/power_supply/BAT1/power_now)
  br=$(cat /sys/class/backlight/*/brightness 2>/dev/null | head -1)/$(cat /sys/class/backlight/*/max_brightness 2>/dev/null | head -1)
  awk -v t=$(date +%T) -v a=$ac -v x=$b0 -v y=$b1 -v br=$br "BEGIN{printf \"%s,%s,%.2f,%.2f,%.2f,%s\n\",t,a,x/1e6,y/1e6,(x+y)/1e6,br}" >> $L
  sleep 10
done
