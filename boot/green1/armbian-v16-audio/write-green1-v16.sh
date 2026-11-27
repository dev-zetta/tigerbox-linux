#!/bin/sh
# Run only on Green1's v15 USB shell after staging the v16 tail.
set -eu

cid=15010038475446345206f710fe168895
old_tail=d9af27cdeee6c86f45c2ea3a57a07cff51b68ba1ff0d4e99f42b8d224b91a6b2
resource=3029cbad67136250d14affac15cc761b156e81337ed27e65664edf3aca133645
new_tail=a7871dcc1dcb3f645b87c4552126f0aef6308e4eed8acc37d83cffa51d4115e5
tail=/var/tmp/green1-audio-v16.img
saved_tail=/var/tmp/green1-v15-tail-rollback.img
armed=0

sha() { sha256sum "$1" | cut -d ' ' -f 1; }
resource_sha() { dd if=/dev/mmcblk0 bs=512 skip=24576 count=8192 status=none | sha256sum | cut -d ' ' -f 1; }
rollback() {
    if [ "$armed" = 1 ]; then
        printf 'v16 write failed; restoring saved v15 tail\n' >&2
        dd if="$saved_tail" of=/dev/mmcblk0p3 bs=4096 count=2048 conv=fsync status=none || true
        sync
        printf 'restored tail: %s\n' "$(sha /dev/mmcblk0p3)" >&2
    fi
}
trap rollback EXIT

[ "$(cat /sys/class/block/mmcblk0/device/cid)" = "$cid" ]
[ "$(uname -r)" = 6.6.89-tigerbox-armbian-audio-v15 ]
[ "$(cat /sys/class/block/mmcblk0/size)" = 15269888 ]
[ "$(cat /sys/class/block/mmcblk0/mmcblk0p3/start)" = 15253504 ]
[ "$(cat /sys/class/block/mmcblk0/mmcblk0p3/size)" = 16384 ]
[ "$(cat /sys/block/mmcblk0/force_ro)" = 0 ]
[ "$(sha /dev/mmcblk0p3)" = "$old_tail" ]
[ "$(resource_sha)" = "$resource" ]
[ "$(sha "$tail")" = "$new_tail" ]

if [ -e "$saved_tail" ]; then
    printf 'Rollback file already exists; refusing to overwrite it\n' >&2
    exit 1
fi
dd if=/dev/mmcblk0p3 of="$saved_tail" bs=4096 count=2048 conv=fsync status=none
[ "$(sha "$saved_tail")" = "$old_tail" ]

armed=1
dd if="$tail" of=/dev/mmcblk0p3 bs=4096 count=2048 conv=fsync status=none
[ "$(sha /dev/mmcblk0p3)" = "$new_tail" ]
[ "$(resource_sha)" = "$resource" ]
sync
armed=0
trap - EXIT
printf 'Green1 v16 boot tail write and readback verified: tail=%s resource=%s\n' "$new_tail" "$resource"
