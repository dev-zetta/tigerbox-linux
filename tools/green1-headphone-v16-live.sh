#!/bin/sh
# Bounded low-level headphone playback; restores the initial ALSA route.
set -eu
[ "$(cat /sys/class/block/mmcblk0/device/cid)" = 15010038475446345206f710fe168895 ]
[ "$(uname -r)" = 6.6.89-tigerbox-armbian-audio-v16 ]
[ -e /dev/snd/pcmC0D0p ]
original_path=$(amixer -c 0 sget 'Playback Path' | tail -1 | sed "s/.*Item0: '//; s/'$//")
case "$original_path" in OFF|SPK|HP|HP_NO_MIC) ;; *) exit 1 ;; esac
cleanup() { amixer -q -c 0 sset 'Playback Path' "$original_path" || true; }
trap cleanup EXIT HUP INT TERM

printf 'EXTCON_BEFORE='; tr '\n' ' ' </sys/class/extcon/extcon1/state; printf '\n'
amixer -q -c 0 sset 'Playback Path' OFF
amixer -q -c 0 sset 'Playback Path' HP_NO_MIC
python3 - <<'PY'
import math, struct, wave
with wave.open('/var/tmp/green1-headphone-440.wav', 'wb') as out:
    out.setnchannels(2)
    out.setsampwidth(2)
    out.setframerate(48000)
    frame = bytearray()
    for index in range(48000 * 8):
        sample = round(3276 * math.sin(2 * math.pi * 440 * index / 48000))
        frame.extend(struct.pack('<hh', sample, sample))
    out.writeframes(frame)
PY
printf 'GREEN1_HEADPHONE_LOW_LEVEL_TONE_START\n'
aplay -D hw:0,0 /var/tmp/green1-headphone-440.wav > /var/tmp/green1-headphone-440.log 2>&1 &
tone_pid=$!
sleep 1
cat /sys/kernel/debug/gpio | grep 'gpio-116 ' || true
amixer -c 0 sget 'Playback Path' | tail -1
wait "$tone_pid"
tail -8 /var/tmp/green1-headphone-440.log
printf 'GREEN1_HEADPHONE_LOW_LEVEL_TONE_END\n'
