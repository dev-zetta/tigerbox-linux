#!/bin/sh
# Run only on Green1's currently booted v14 USB shell after staging both v15 files.
set -eu

cid=15010038475446345206f710fe168895
old_tail=ccb6b0061723edc90a1ffc020a6d4d085342a061229d8aa1797eaab142bdbeb0
old_resource=d558708f46dbe6867e5637550cb15f7d47ee74c909fa913a8ee326288c48473b
old_sector=5d9b48fafc059270db3ad53f7812dd590e08164bc6692b0fa041f5004c8a1275
new_tail=d9af27cdeee6c86f45c2ea3a57a07cff51b68ba1ff0d4e99f42b8d224b91a6b2
new_resource=3029cbad67136250d14affac15cc761b156e81337ed27e65664edf3aca133645
new_sector=1a160112bce9a9c56699d2776048ba1ce0906f54dee142cc56d2e26790cab618
tail=/var/tmp/green1-audio-v15.img
sector=/var/tmp/green1-audio-v15-sector
saved_tail=/var/tmp/green1-v14-tail-rollback.img
saved_sector=/var/tmp/green1-v14-sector-rollback.img
armed=0

sha() { sha256sum "$1" | cut -d ' ' -f 1; }
resource_sha() { dd if=/dev/mmcblk0 bs=512 skip=24576 count=8192 status=none | sha256sum | cut -d ' ' -f 1; }
sector_sha() { dd if=/dev/mmcblk0 bs=512 skip=24581 count=1 status=none | sha256sum | cut -d ' ' -f 1; }
rollback() {
    if [ "$armed" = 1 ]; then
        printf 'v15 write failed; restoring saved v14 boot data\n' >&2
        dd if="$saved_tail" of=/dev/mmcblk0p3 bs=4096 count=2048 conv=fsync status=none || true
        dd if="$saved_sector" of=/dev/mmcblk0 bs=512 seek=24581 count=1 conv=fsync,notrunc status=none || true
        sync
        printf 'restored tail: %s\n' "$(sha /dev/mmcblk0p3)" >&2
        printf 'restored resource: %s\n' "$(resource_sha)" >&2
    fi
}
trap rollback EXIT

[ "$(cat /sys/class/block/mmcblk0/device/cid)" = "$cid" ]
[ "$(uname -r)" = 6.6.89-tigerbox-armbian-sn3199-v14 ]
[ "$(cat /sys/class/block/mmcblk0/size)" = 15269888 ]
[ "$(cat /sys/class/block/mmcblk0/mmcblk0p3/start)" = 15253504 ]
[ "$(cat /sys/class/block/mmcblk0/mmcblk0p3/size)" = 16384 ]
[ "$(cat /sys/block/mmcblk0/force_ro)" = 0 ]
[ "$(sha /dev/mmcblk0p3)" = "$old_tail" ]
[ "$(resource_sha)" = "$old_resource" ]
[ "$(sector_sha)" = "$old_sector" ]
[ "$(sha "$tail")" = "$new_tail" ]
[ "$(sha "$sector")" = "$new_sector" ]

if [ -e "$saved_tail" ] || [ -e "$saved_sector" ]; then
    printf 'Rollback files already exist; refusing to overwrite them\n' >&2
    exit 1
fi
dd if=/dev/mmcblk0p3 of="$saved_tail" bs=4096 count=2048 conv=fsync status=none
dd if=/dev/mmcblk0 of="$saved_sector" bs=512 skip=24581 count=1 conv=fsync status=none
[ "$(sha "$saved_tail")" = "$old_tail" ]
[ "$(sha "$saved_sector")" = "$old_sector" ]

armed=1
dd if="$tail" of=/dev/mmcblk0p3 bs=4096 count=2048 conv=fsync status=none
[ "$(sha /dev/mmcblk0p3)" = "$new_tail" ]
dd if="$sector" of=/dev/mmcblk0 bs=512 seek=24581 count=1 conv=fsync,notrunc status=none
[ "$(sector_sha)" = "$new_sector" ]
[ "$(resource_sha)" = "$new_resource" ]
sync
armed=0
trap - EXIT
printf 'Green1 v15 boot write and readback verified: tail=%s resource=%s\n' "$new_tail" "$new_resource"
