#!/bin/sh
# live test of iwlmvm power_scheme=3 with automatic rollback if Wi-Fi does not come back in 90 s
L=/root/wifi-ps-test.log; : > $L
log(){ echo "$(date +%T) $*" >> $L; sync; }
up(){ ping -c1 -W2 -I wlan0 192.168.1.1 >/dev/null 2>&1; }
log "before: scheme=$(cat /sys/module/iwlmvm/parameters/power_scheme) ping=$(up && echo ok || echo fail)"
reload(){ rc-service wpa_supplicant stop >/dev/null 2>&1; P=$(cat /var/run/udhcpc.wlan0.pid 2>/dev/null); [ -n "$P" ] && kill $P 2>/dev/null
  modprobe -r iwlmvm iwlwifi; sleep 2; modprobe iwlwifi; sleep 3
  rc-service wpa_supplicant start >/dev/null 2>&1; sleep 6; doas_dhcp=1; udhcpc -b -i wlan0 -p /var/run/udhcpc.wlan0.pid >/dev/null 2>&1; }
reload
ok=0; for i in $(seq 1 30); do up && { ok=1; break; }; sleep 3; done
log "after reload with modprobe.d scheme: scheme=$(cat /sys/module/iwlmvm/parameters/power_scheme) power_save=$(cat /sys/module/iwlwifi/parameters/power_save) ok=$ok"
if [ $ok = 0 ]; then
  log "ROLLBACK: removing iwlwifi-powersave.conf and reloading"
  mv /etc/modprobe.d/iwlwifi-powersave.conf /root/iwlwifi-powersave.conf.disabled
  reload; for i in $(seq 1 30); do up && break; sleep 3; done
  log "after rollback: scheme=$(cat /sys/module/iwlmvm/parameters/power_scheme) ping=$(up && echo ok || echo fail)"
fi
log DONE
