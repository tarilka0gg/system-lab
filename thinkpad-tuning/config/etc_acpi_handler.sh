#!/bin/sh
# vim: set ts=4 sw=4:
#
# This is the default ACPI handler script that is configured in
# /etc/acpi/events/anything to be called for every ACPI event.
# You can edit it and add your own actions; treat it as a configuration file.
#
# lid-closed, power-supply-ac and suspend are scripts located in
# /usr/share/acpid/.
#
PATH="/usr/share/acpid:$PATH"
alias log='logger -t acpid'

# powerd re-reads AC/online only after this marker (or once a minute): every read of it costs EC transactions
case "$1" in ac_adapter*) mkdir -p /run/powerd && : > /run/powerd/ac-event; logger -t acpid "ac_adapter event $4"
	read pdp_ < /run/powerd/pid 2>/dev/null; [ -n "$pdp_" ] && [ -d "/proc/$pdp_" ] && kill -USR1 "$pdp_" 2>/dev/null ;; esac

# <dev-class>:<dev-name>:<notif-value>:<sup-value>
case "$1:$2:$3:$4" in

button/power:PWRF:* | button/power:PBTN:*)
	log 'Power button pressed'
	# If we have a lid (notebook), suspend to RAM, otherwise power off.
	for f in /proc/acpi/button/lid/LID*; do break; done
	if [ -e "$f" ]; then
		suspend
	else
		poweroff
	fi
;;
button/sleep:SLPB:*)
	log 'Sleep button pressed'
	suspend
;;
button/lid:*:close:*)
	if [ -e /run/no-lid-sleep ]; then
		log "Lid closed (sleep disabled by lidsleep off): screen off only"
		su tarilka0gg -s /bin/sh -c "DISPLAY=:0 XAUTHORITY=/home/tarilka0gg/.Xauthority xset dpms force off" 2>/dev/null
		exit 0
	fi
	log 'Lid closed'
	# Suspend to RAM if AC adapter is not connected - unless audio is playing: then screen off only, and powerd
	# suspends once the audio has been stopped for a minute (marker /run/powerd/lid-audio).
	power-supply-ac && exit 0
	if /usr/local/bin/audio-playing; then
		log "Lid closed while audio plays: screen off, no suspend until the audio stops"
		su tarilka0gg -s /bin/sh -c "DISPLAY=:0 XAUTHORITY=/home/tarilka0gg/.Xauthority xset dpms force off" 2>/dev/null
		mkdir -p /run/powerd && : > /run/powerd/lid-audio
		exit 0
	fi
	suspend
;;
button/lid:*:open:*)
	rm -f /run/powerd/lid-audio
;;
ac_adapter:*:*:*0)
	log 'AC adapter unplugged'
	# Suspend to RAM if notebook's lid is closed (same audio rule as above).
	[ -e /run/no-lid-sleep ] && exit 0
	lid-closed || exit 0
	if /usr/local/bin/audio-playing; then
		log "Unplugged with lid closed while audio plays: no suspend until the audio stops"
		mkdir -p /run/powerd && : > /run/powerd/lid-audio
		exit 0
	fi
	suspend
;;
esac

exit 0
