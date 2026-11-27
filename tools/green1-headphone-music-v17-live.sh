#!/bin/sh
# Test the same 44.1 kHz music through Green1's codec headphone output.
set -eu
[ "$(cat /sys/class/block/mmcblk0/device/cid)" = 15010038475446345206f710fe168895 ]
[ "$(uname -r)" = 6.6.89-tigerbox-armbian-audio-v17 ]
[ "$(grep HEADPHONE= /sys/class/extcon/extcon1/state | cut -d= -f2)" = 1 ]
clip=/var/tmp/green1-emotional-piano.wav
[ "$(sha256sum "$clip" | cut -d ' ' -f 1)" = 9661f81d37c59f230b324b830ab68c0482336af3ec117c92e73108ffb4095f15 ]
original_path=$(amixer -c 0 sget 'Playback Path' | tail -1 | sed "s/.*Item0: '//; s/'$//")
case "$original_path" in OFF|SPK|HP|HP_NO_MIC|SPK_HP) ;; *) exit 1 ;; esac
cleanup() {
    amixer -q -c 0 sset 'Playback Path' OFF || true
    amixer -q -c 0 sset 'Playback Path' "$original_path" || true
}
trap cleanup EXIT HUP INT TERM
amixer -q -c 0 sset 'Playback Path' OFF
amixer -q -c 0 sset 'Playback Path' HP_NO_MIC
printf 'GREEN1_HEADPHONE_MUSIC_START\n'
timeout 25s aplay -D hw:0,0 "$clip" >/var/tmp/green1-v17-headphone-music.log 2>&1 &
player_pid=$!
sleep 2
grep -E 'gpio-(30|116) ' /sys/kernel/debug/gpio
amixer -c 0 sget 'Playback Path' | tail -1
wait "$player_pid"
tail -5 /var/tmp/green1-v17-headphone-music.log
printf 'ABORTS='; dmesg | grep -c 'imprecise external abort' || true
printf 'GREEN1_HEADPHONE_MUSIC_END\n'
