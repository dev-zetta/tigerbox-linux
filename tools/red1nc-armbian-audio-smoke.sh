#!/bin/sh
# One-time speaker check in Red1NC's full Armbian userspace.
set -u

mkdir -p /var/log/tigerbox /var/lib/tigerbox
exec >>/var/log/tigerbox/armbian-audio-smoke.log 2>&1
say() {
    echo "$*"
    echo "$*" >/dev/tty1 2>/dev/null || true
}
echo "=== Armbian audio smoke start $(date -u +%FT%TZ) ==="
echo "kernel=$(uname -r)"
echo "cid=$(cat /sys/block/mmcblk0/device/cid 2>/dev/null)"
echo "root=$(findmnt -n -o SOURCE / 2>/dev/null)"
echo "wav_sha256=$(sha256sum /usr/local/share/tigerbox/Emotional_piano.wav 2>/dev/null)"

snapshot() {
    echo "=== audio state: $1, uptime=$(cut -d' ' -f1 /proc/uptime) ==="
    /usr/bin/amixer -D hw:0 sget 'Playback Path' || true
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

if [ "$(cat /sys/block/mmcblk0/device/cid 2>/dev/null)" != 15010038475446345206de9c4852a773 ]; then
    say 'RED1NC AUDIO: wrong eMMC CID; stopped'
    exit 2
fi
if [ "$(sha256sum /usr/local/share/tigerbox/Emotional_piano.wav 2>/dev/null | cut -d' ' -f1)" != 9661f81d37c59f230b324b830ab68c0482336af3ec117c92e73108ffb4095f15 ]; then
    say 'RED1NC AUDIO: piano WAV differs from RAM control; stopped'
    exit 6
fi

# Capture the service timeline on eMMC after Armbian reaches its normal userspace.
timeout 15s sh -c '
    echo "=== boot diagnostics $(date -u +%FT%TZ) ==="
    systemd-analyze time
    systemd-analyze critical-chain
    systemd-analyze blame
    systemctl --failed --no-pager --plain
    journalctl -b -o short-monotonic --no-pager
' >/var/log/tigerbox/boot-diagnostics.txt 2>&1 || echo 'boot_diagnostics=incomplete_or_timed_out'

attempt=0
while [ ! -c /dev/snd/pcmC0D0p ] && [ "$attempt" -lt 90 ]; do
    sleep 1
    attempt=$((attempt + 1))
done
if [ ! -c /dev/snd/pcmC0D0p ]; then
    say 'RED1NC AUDIO: ALSA playback device missing'
    ls -l /dev/snd || true
    exit 3
fi

say 'RED1NC ARMBIAN SPEAKER TEST IN 20 SECONDS'
/usr/bin/aplay -l || true
sleep 20

cleanup() {
    /usr/bin/amixer -D hw:0 sset 'Playback Path' OFF || true
}
trap cleanup EXIT HUP INT TERM

snapshot before_route_change
# The RK3128 codec only powers playback up on a transition from OFF.
if ! /usr/bin/amixer -D hw:0 sset 'Playback Path' OFF; then
    say 'RED1NC AUDIO: mixer OFF selection failed'
    exit 4
fi
if ! /usr/bin/amixer -D hw:0 sset 'Playback Path' SPK; then
    say 'RED1NC AUDIO: mixer SPK selection failed'
    exit 4
fi
snapshot after_off_to_spk
round=1
while [ "$round" -le 3 ]; do
    echo "Piano playback ${round}/3 at $(date -u +%FT%TZ)"
    say "RED1NC ARMBIAN PIANO ${round}/3"
    /usr/bin/aplay -D hw:0,0 /usr/local/share/tigerbox/Emotional_piano.wav &
    player_pid=$!
    sleep 1
    snapshot "piano_${round}_live"
    wait "$player_pid"
    player_status=$?
    if [ "$player_status" -ne 0 ]; then
        say "RED1NC AUDIO: aplay failed in round ${round}"
        exit 5
    fi
    say "RED1NC AUDIO: aplay round ${round} exited 0"
    round=$((round + 1))
    [ "$round" -le 3 ] && sleep 6
done

echo "Playback completed at $(date -u +%FT%TZ)"
touch /var/lib/tigerbox/armbian-audio-smoke.done
say 'RED1NC ARMBIAN AUDIO TEST COMPLETE'
