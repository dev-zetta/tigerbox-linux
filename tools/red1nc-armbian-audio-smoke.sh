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

if [ "$(cat /sys/block/mmcblk0/device/cid 2>/dev/null)" != 15010038475446345206de9c4852a773 ]; then
    say 'RED1NC AUDIO: wrong eMMC CID; stopped'
    exit 2
fi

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

if ! /usr/bin/amixer -D hw:0 sset 'Playback Path' SPK; then
    say 'RED1NC AUDIO: mixer SPK selection failed'
    exit 4
fi
round=1
while [ "$round" -le 3 ]; do
    echo "Piano playback ${round}/3 at $(date -u +%FT%TZ)"
    say "RED1NC ARMBIAN PIANO ${round}/3"
    if ! /usr/bin/aplay -D hw:0,0 /usr/local/share/tigerbox/Emotional_piano.wav; then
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
