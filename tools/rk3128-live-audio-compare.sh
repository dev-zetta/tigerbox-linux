#!/bin/sh
# Run one matched speaker trial in an existing Green1 or Red1NC Linux shell.
set -eu

expected_wav=9661f81d37c59f230b324b830ab68c0482336af3ec117c92e73108ffb4095f15
wav=${1:-/usr/local/share/tigerbox/Emotional_piano.wav}
cid=$(cat /sys/block/mmcblk0/device/cid)
case "$cid" in
    15010038475446345206f710fe168895) unit=Green1 ;;
    15010038475446345206de9c4852a773) unit=Red1NC ;;
    *) echo "Unknown eMMC CID: $cid" >&2; exit 2 ;;
esac
[ "$(sha256sum "$wav" | cut -d' ' -f1)" = "$expected_wav" ] || {
    echo 'WAV hash does not match the audible RAM control' >&2
    exit 3
}
[ -c /dev/snd/pcmC0D0p ] || { echo 'ALSA playback device missing' >&2; exit 4; }

route() {
    amixer -D hw:0 sget 'Playback Path' | sed -n "s/.*Item0: '\([^']*\)'.*/\1/p"
}
original=$(route)
case "$original" in OFF|RCV|SPK|HP|HP_NO_MIC|BT|SPK_HP|RING_SPK|RING_HP|RING_HP_NO_MIC|RING_SPK_HP) ;; *) echo "Unexpected initial route: $original" >&2; exit 5 ;; esac
restore() {
    amixer -q -D hw:0 sset 'Playback Path' OFF || true
    if [ "$original" != OFF ]; then
        amixer -q -D hw:0 sset 'Playback Path' "$original" || true
    fi
}
trap restore EXIT

snapshot() {
    echo "=== $1 uptime=$(cut -d' ' -f1 /proc/uptime) ==="
    echo "route=$(route)"
    if [ -r /sys/kernel/debug/gpio ]; then
        grep -E 'gpio-(30|116) ' /sys/kernel/debug/gpio || true
    else
        echo 'gpio_debug=unavailable'
    fi
    if [ -r /sys/kernel/debug/regmap/20030000.codec/registers ]; then
        grep -E '^(0a0|0b4|0b8):' /sys/kernel/debug/regmap/20030000.codec/registers || true
    else
        echo 'codec_regmap=unavailable'
    fi
    if [ -r /sys/class/extcon/extcon1/state ]; then
        cat /sys/class/extcon/extcon1/state
    fi
}

echo "unit=$unit cid=$cid kernel=$(uname -r) wav_sha256=$expected_wav"
echo "root=$(findmnt -n -o SOURCE / 2>/dev/null || true)"
snapshot before
amixer -q -D hw:0 sset 'Playback Path' OFF
amixer -q -D hw:0 sset 'Playback Path' SPK
snapshot after_off_to_spk
timeout 25s aplay -D hw:0,0 "$wav" &
player=$!
sleep 1
snapshot during_playback
if wait "$player"; then status=0; else status=$?; fi
echo "aplay_exit=$status"
snapshot after_playback
exit "$status"
