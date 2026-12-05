#!/bin/sh
# long validation of one point: idle first (where it failed), then y-cruncher all-core, then single-core
MV=$1; IDLE=$2; YA=$3; YS=$4
U=/usr/local/bin/uv.py; YC=/opt/y-cruncher/y-cruncher; LOG=/root/uv-campaign.log; CSV=/root/uv-thinkpad.csv
log(){ echo "$(date +%T) $*" >> $LOG; sync; }
mce(){ dmesg | grep -ciE "mce:|machine check|hardware error"; }
ycbad(){ grep -aviE 'stop on error' $1 | grep -qaiE 'exception|mismatch|: *failed|failed with|error\(s\) encountered|error encountered' && echo FAIL && return; grep -qa Passed $1 && echo PASS || echo FAIL_NORESULT; }
modprobe msr
m0=$(mce)
log "===== LONG VALIDATION core=$MV cache=$MV (idle ${IDLE}s, allcore ${YA}s, single ${YS}s)"
$U set $MV $MV >/dev/null; log "  mailbox: $($U read)"
# idle in steps so a crash shows how far it got
t=0; while [ $t -lt $IDLE ]; do sleep 300; t=$((t+300)); log "  idle ${t}s ok"; done
for p in /sys/devices/system/cpu/cpufreq/policy*; do echo performance > $p/energy_performance_preference; done
( cd /opt/y-cruncher && timeout $((YA+60)) $YC stress -M:2G -D:60 -TL:$YA </dev/null ) > /root/yc-long-all.log 2>&1; ra=$(ycbad /root/yc-long-all.log); log "  allcore=$ra"
if [ $ra = PASS ]; then ( cd /opt/y-cruncher && timeout $((YS+60)) taskset -c 2 $YC stress -M:512M -D:60 -TL:$YS </dev/null ) > /root/yc-long-one.log 2>&1; rs=$(ycbad /root/yc-long-one.log); else rs=SKIP; fi
log "  single=$rs"
for p in /sys/devices/system/cpu/cpufreq/policy*; do echo balance_performance > $p/energy_performance_preference; done
dm=$(( $(mce) - m0 )); v=PASS; [ $ra != PASS ] && v=FAIL_ALLCORE; [ $rs != PASS ] && [ $v = PASS ] && v=FAIL_SINGLE; [ $dm -gt 0 ] && v=FAIL_MCE
echo "$(date +%F_%T),$MV,$MV,$ra,$rs,PASS(${IDLE}s),$dm,LONG_$v,,,,," >> $CSV; sync
log "VERDICT long core=$MV: $v (offset left at $MV until reboot)"
[ $v = PASS ] || $U set 0 0 >/dev/null
log "DONE"
