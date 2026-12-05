#!/bin/sh
# uv-campaign: CORE-only bracket, CACHE=0. Usage: uvc.sh "-70 -80 ..." <yc_allcore_s> <yc_single_s> <idle_s>
POINTS=$1; YA=$2; YS=$3; ID=$4
U=/usr/local/bin/uv.py; YC=/opt/y-cruncher/y-cruncher
LOG=/root/uv-campaign.log; CSV=/root/uv-thinkpad.csv
modprobe msr
[ -f $CSV ] || echo "time,core_mv,cache_mv,allcore,single,idle,mce,verdict,vcore_allcore_mv,freq_allcore_mhz,vcore_single_mv,freq_single_mhz,maxtemp_c" > $CSV
EPP_OLD=$(cat /sys/devices/system/cpu/cpufreq/policy0/energy_performance_preference)
epp(){ for p in /sys/devices/system/cpu/cpufreq/policy*; do echo $1 > $p/energy_performance_preference; done; }
mce(){ dmesg | grep -ciE "mce:|machine check|hardware error"; }
vid(){ python3 -c "
import os,struct
f=os.open('/dev/cpu/$1/msr',os.O_RDONLY); v=struct.unpack('<Q',os.pread(f,8,0x198))[0]; print(round(((v>>32)&0xffff)/8192*1000))"; }
temp(){ cat /sys/class/thermal/thermal_zone*/temp | sort -n | tail -1 | awk '{print int($1/1000)}'; }
ycbad(){ grep -aviE 'stop on error' $1 | grep -qaiE 'exception|mismatch|: *failed|failed with|error\(s\) encountered|error encountered' && echo FAIL && return; grep -qa Passed $1 && echo PASS || echo FAIL_NORESULT; }
log(){ echo "$(date +%T) $*" >> $LOG; sync; }
epp performance
for mv in $POINTS; do
  log "START core=$mv cache=$mv"
  $U set $mv $mv >/dev/null; log "  mailbox: $($U read)"
  m0=$(mce); mt=0
  # 1 all-core
  ( cd /opt/y-cruncher && timeout $((YA+60)) $YC stress -M:2G -D:60 -TL:$YA </dev/null ) > /root/yc-all-$mv.log 2>&1 &
  sleep 90; va=$(vid 0); fa=$(awk '{s+=$1}END{print int(s/NR/1000)}' /sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq); t=$(temp); [ $t -gt $mt ] && mt=$t
  wait; ra=$(ycbad /root/yc-all-$mv.log); log "  allcore=$ra vcore=${va} freq=${fa} temp=$t"
  # 2 single-core boost
  if [ $ra = PASS ]; then
    ( cd /opt/y-cruncher && timeout $((YS+60)) taskset -c 2 $YC stress -M:512M -D:60 -TL:$YS </dev/null ) > /root/yc-one-$mv.log 2>&1 &
    sleep 60; vs=$(vid 2); fs=$(($(cat /sys/devices/system/cpu/cpu2/cpufreq/scaling_cur_freq)/1000)); t=$(temp); [ $t -gt $mt ] && mt=$t
    wait; rs=$(ycbad /root/yc-one-$mv.log); log "  single=$rs vcore=${vs} freq=${fs}"
  else rs=SKIP; fi
  # 3 idle
  if [ $rs = PASS ]; then epp $EPP_OLD; sleep $ID; epp performance; ri=PASS; log "  idle survived ${ID}s"; else ri=SKIP; fi
  dm=$(( $(mce) - m0 ))
  v=PASS; [ $ra != PASS ] && v=FAIL_ALLCORE; [ $rs != PASS ] && [ $v = PASS ] && v=FAIL_SINGLE; [ $dm -gt 0 ] && v=FAIL_MCE
  echo "$(date +%F_%T),$mv,$mv,$ra,$rs,$ri,$dm,$v,$va,$fa,$vs,$fs,$mt" >> $CSV; sync
  log "VERDICT core=$mv: $v"
  [ $v != PASS ] && break
done
$U set 0 0 >/dev/null; epp $EPP_OLD; log "DONE, offset reset to 0"
