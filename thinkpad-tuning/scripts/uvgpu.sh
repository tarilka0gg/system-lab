#!/bin/sh
# iGPU undervolt bracket. CPU core/cache stay at $CPU. Usage: uvgpu.sh <cpu_mV> "<gpu points>" <vk_s> <gears_s> <idle_s>
CPU=$1; POINTS=$2; VK=$3; GE=$4; ID=$5
P=/usr/local/bin/uvplane.py; LOG=/root/uv-gpu.log; CSV=/root/uv-gpu.csv
log(){ echo "$(date +%T) $*" >> $LOG; sync; }
hang(){ dmesg | grep -ciE "gpu hang|i915.*(reset|hang|error)|ring .* stuck|mce:|hardware error"; }
X="DISPLAY=:0 XAUTHORITY=/home/tarilka0gg/.Xauthority"
gfxw(){ R=/sys/class/powercap/intel-rapl:0/intel-rapl:0:1/energy_uj; a=$(cat $R); sleep 10; b=$(cat $R); awk -v d=$((b-a)) 'BEGIN{printf "%.2f",d/10e6}'; }
modprobe msr
[ -f $CSV ] || echo "time,cpu_mv,gpu_mv,vkmark,vk_score,gears,gfx_w,gt_mhz,idle,hangs,verdict" > $CSV
$P set 0 $CPU >/dev/null; $P set 2 $CPU >/dev/null
for mv in $POINTS; do
  log "START gpu=$mv (cpu core/cache=$CPU)"
  $P set 1 $mv >/dev/null; log "  mailbox: $($P read)"
  h0=$(hang)
  su tarilka0gg -s /bin/sh -c "$X timeout $((VK+30)) vkmark --run-forever 2>&1 | tail -5" > /root/vk-$mv.log 2>&1 &
  VP=$!; sleep $VK; pkill -x vkmark; wait $VP 2>/dev/null
  vh=$(( $(hang) - h0 )); vr=PASS; [ $vh -gt 0 ] && vr=FAIL_HANG
  sc=$(grep -o "Score: [0-9]*" /root/vk-$mv.log | tail -1 | cut -d" " -f2)
  log "  vkmark=$vr score=${sc:-?}"
  su tarilka0gg -s /bin/sh -c "$X vblank_mode=0 timeout $GE glxgears -fullscreen >/dev/null 2>&1" &
  sleep 20; w=$(gfxw); f=$(cat /sys/class/drm/card1/gt_act_freq_mhz); wait
  gh=$(( $(hang) - h0 )); gr=PASS; [ $gh -gt 0 ] && gr=FAIL_HANG
  log "  gears=$gr gfx=${w}W gt=${f}MHz"
  if [ $gr = PASS ]; then sleep $ID; ir=PASS; log "  idle ${ID}s ok"; else ir=SKIP; fi
  hn=$(( $(hang) - h0 )); v=PASS; [ $hn -gt 0 ] && v=FAIL_HANG
  echo "$(date +%F_%T),$CPU,$mv,$vr,${sc:-},$gr,$w,$f,$ir,$hn,$v" >> $CSV; sync
  log "VERDICT gpu=$mv: $v"
  [ $v = PASS ] || break
done
$P set 1 0 >/dev/null; log "DONE gpu offset reset to 0 (cpu stays $CPU): $($P read)"
