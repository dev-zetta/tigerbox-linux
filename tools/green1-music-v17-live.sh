#!/bin/sh
# Play the archived CC0 clip through Green1's speaker route, then restore ALSA.
set -eu
[ "$(cat /sys/class/block/mmcblk0/device/cid)" = 15010038475446345206f710fe168895 ]
[ "$(uname -r)" = 6.6.89-tigerbox-armbian-audio-v17 ]
[ "$(grep HEADPHONE= /sys/class/extcon/extcon1/state | cut -d= -f2)" = 0 ]
clip=/var/tmp/green1-emotional-piano.wav
[ "$(sha256sum "$clip" | cut -d ' ' -f 1)" = 9661f81d37c59f230b324b830ab68c0482336af3ec117c92e73108ffb4095f15 ]
original_path=$(amixer -c 0 sget 'Playback Path' | tail -1 | sed "s/.*Item0: '//; s/'$//")
case "$original_path" in OFF|SPK|HP|HP_NO_MIC) ;; *) exit 1 ;; esac
light_off() {
    python3 -c 'import os,fcntl; f=os.open("/dev/i2c-2",os.O_WRONLY); fcntl.ioctl(f,0x0706,0x64); os.write(f,bytes((0,0))); os.close(f)' || true
}
cleanup() {
    light_off
    amixer -q -c 0 sset 'Playback Path' "$original_path" || true
}
trap cleanup EXIT HUP INT TERM

amixer -q -c 0 sset 'Playback Path' OFF
amixer -q -c 0 sset 'Playback Path' SPK
python3 -c 'import os,fcntl; s=((0,1),(3,0x14),(4,0x47),(1,7),(7,255),(8,255),(8,255),(0x26,0),(0x10,0)); f=os.open("/dev/i2c-2",os.O_WRONLY); fcntl.ioctl(f,0x0706,0x64); assert all(os.write(f,bytes(p))==2 for p in s); os.close(f)'
printf 'GREEN1_CC0_MUSIC_START\n'
printf 'ABORTS_BEFORE='; dmesg | grep -c 'imprecise external abort' || true
timeout 25s aplay -D hw:0,0 "$clip" > /var/tmp/green1-v17-music.log 2>&1 &
player_pid=$!
sleep 1
grep -E 'gpio-(30|116) ' /sys/kernel/debug/gpio
cat /sys/kernel/debug/regmap/20030000.codec/registers > /var/tmp/green1-codec-spk-live.txt
grep -E '^(0a0|0b4|0b8):' /var/tmp/green1-codec-spk-live.txt
amixer -c 0 sget 'Playback Path' | tail -1
wait "$player_pid"
tail -10 /var/tmp/green1-v17-music.log
printf 'ABORTS_AFTER='; dmesg | grep -c 'imprecise external abort' || true
printf 'GREEN1_CC0_MUSIC_END\n'
