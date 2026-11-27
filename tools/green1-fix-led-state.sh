#!/bin/sh
# Green1-only workaround for Armbian's empty trigger= LED state entries.
set -eu

[ "$(cat /sys/class/block/mmcblk0/device/cid)" = 15010038475446345206f710fe168895 ]
case "$(uname -r)" in 6.6.89-tigerbox-armbian-audio-v17) ;; *) exit 1 ;; esac
[ -d /sys/class/leds ]
state=/etc/armbian-leds.conf
backup=/etc/armbian-leds.conf.green1-before-empty-trigger-fix
dropin=/etc/systemd/system/armbian-led-state.service.d/20-sanitize-empty-triggers.conf
[ -f "$state" ]
[ ! -e "$backup" ]
grep -q '^trigger=$' "$state"
cp -p "$state" "$backup"
mkdir -p "$(dirname "$dropin")"
cat >"$dropin" <<'EOF'
[Service]
ExecStartPre=/bin/sed -i '/^trigger=$/d' /etc/armbian-leds.conf
EOF
systemctl daemon-reload
systemctl reset-failed armbian-led-state.service
systemctl start armbian-led-state.service
[ "$(systemctl is-active armbian-led-state.service)" = active ]
printf 'Green1 LED state service repaired: '
systemctl is-system-running
