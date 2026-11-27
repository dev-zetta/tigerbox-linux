#!/bin/sh
# Bounded Green1 v17 stereo playback test at factory codec gain.
set -eu
[ "$(cat /sys/class/block/mmcblk0/device/cid)" = 15010038475446345206f710fe168895 ]
[ "$(uname -r)" = 6.6.89-tigerbox-armbian-audio-v17 ]
[ -e /dev/snd/pcmC0D0p ]
[ "$(cat /sys/class/extcon/extcon1/state | grep HEADPHONE= | cut -d= -f2)" = 0 ]
find /sys/kernel/debug/pinctrl -name pinmux-pins -exec grep "pin 30 (gpio0-30)" {} \;
original_path=$(amixer -c 0 sget 'Playback Path' | tail -1 | tr -d '\r')
case "$original_path" in "  Item0: 'OFF'"|"  Item0: 'HP'") ;; *) exit 1 ;; esac
[ "$(gpioinfo gpiochip0 | grep 'line  30:' | grep 'spk-ctl')" != '' ]

light_off() {
    python3 -c 'import os,fcntl; f=os.open("/dev/i2c-2",os.O_WRONLY); fcntl.ioctl(f,0x0706,0x64); os.write(f,bytes((0,0))); os.close(f)' || true
}
cleanup() {
    light_off
    if [ "$original_path" = "  Item0: 'HP'" ]; then
        amixer -q -c 0 sset 'Playback Path' HP || true
    else
        amixer -q -c 0 sset 'Playback Path' OFF || true
    fi
}
trap cleanup EXIT HUP INT TERM

amixer -q -c 0 sset 'Playback Path' OFF
amixer -q -c 0 sset 'Playback Path' SPK
python3 -c 'import os,fcntl; s=((0,1),(3,0x14),(4,0x47),(1,7),(7,255),(8,255),(8,255),(0x26,0),(0x10,0)); f=os.open("/dev/i2c-2",os.O_WRONLY); fcntl.ioctl(f,0x0706,0x64); assert all(os.write(f,bytes(p))==2 for p in s); os.close(f)'

printf 'GREEN1_V17_FACTORY_STEREO_TONE_START\n'
printf 'ABORTS_BEFORE='; dmesg | grep -c 'imprecise external abort' || true
timeout 12s speaker-test -D hw:0,0 -t sine -f 440 -c 2 -r 48000 > /var/tmp/green1-v17-factory-tone.log 2>&1 &
tone_pid=$!
sleep 1
cat /sys/kernel/debug/gpio | grep 'gpio-30 ' || true
amixer -c 0 sget 'Playback Path' | tail -1
cat /sys/kernel/debug/regmap/20030000.codec/registers | grep -E '^0(18|a0|a4|a8|ac|b0|b4|b8):' || true
grep -E 'i2s|acodec' /sys/kernel/debug/clk/clk_summary | head -25 || true
wait "$tone_pid" || true
tail -12 /var/tmp/green1-v17-factory-tone.log
printf 'ABORTS_AFTER='; dmesg | grep -c 'imprecise external abort' || true
printf 'GREEN1_V17_FACTORY_STEREO_TONE_END\n'
