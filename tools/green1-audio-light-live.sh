#!/bin/sh
# Bounded Green1 v15 hardware trial; the v15 speaker-enable DT pin is incorrect.
set -eu
[ "$(cat /sys/class/block/mmcblk0/device/cid)" = 15010038475446345206f710fe168895 ]
[ "$(uname -r)" = 6.6.89-tigerbox-armbian-audio-v15 ]
[ -e /dev/snd/pcmC0D0p ]
[ -e /dev/i2c-2 ]
[ "$(gpioinfo gpiochip0 | grep 'line  30:')" != '' ]

light_off() {
    python3 -c 'import os,fcntl; f=os.open("/dev/i2c-2",os.O_WRONLY); fcntl.ioctl(f,0x0706,0x64); os.write(f,bytes((0,0))); os.close(f)' || true
    gpioset --mode=time --sec=1 gpiochip0 30=0 || true
    amixer -q -c 0 sset 'Playback Path' OFF || true
}
trap light_off EXIT HUP INT TERM

amixer -q -c 0 sset 'Playback Path' SPK
python3 -c 'import os,fcntl; s=((0,1),(3,0x14),(4,0x47),(1,7),(7,255),(8,255),(8,255),(0x26,0),(0x10,0)); f=os.open("/dev/i2c-2",os.O_WRONLY); fcntl.ioctl(f,0x0706,0x64); assert all(os.write(f,bytes(p))==2 for p in s); os.close(f)'
gpioset --mode=time --sec=12 gpiochip0 30=1 &
pin_pid=$!
sleep 1
printf 'GREEN1_AUDIO_LIGHT_TONE_START\n'
timeout 10s speaker-test -D hw:0,0 -t sine -f 440 -c 2 -s 1 -r 48000 > /var/tmp/green1-audio-v15-tone.log 2>&1 || true
printf 'GREEN1_AUDIO_LIGHT_TONE_END\n'
wait "$pin_pid"
tail -12 /var/tmp/green1-audio-v15-tone.log
