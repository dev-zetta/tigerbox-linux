#!/bin/busybox sh
# Run only from Red1NC's RAM shell after host-side CRC and payload checks.
# Arguments are the expected old and new SHA-256 digests, never passwords.
set -eu

old_hash=${1:?expected current-sector SHA-256 required}
new_hash=${2:?expected replacement-sector SHA-256 required}
case "$old_hash$new_hash" in *[!0-9a-f]*) exit 2 ;; esac
[ "${#old_hash}" = 64 ] && [ "${#new_hash}" = 64 ]
sys=/sys/block/mmcblk0
disk=/dev/mmcblk0
candidate=/tmp/red1nc-uboot-env-new
[ "$(cat "$sys/device/cid")" = 15010038475446345206de9c4852a773 ]
[ "$(cat "$sys/size")" = 15269888 ]
[ "$(cat "$sys/mmcblk0p2/start")" = 32768 ]
[ "$(cat "$sys/mmcblk0p2/size")" = 15220736 ]
[ "$(cat "$sys/mmcblk0p3/start")" = 15253504 ]
[ "$(cat "$sys/mmcblk0p3/size")" = 16384 ]
! grep -q '^/dev/mmcblk0p2 ' /proc/mounts
[ "$(wc -c <"$candidate")" = 512 ]
[ "$(sha256sum "$candidate" | cut -d ' ' -f 1)" = "$new_hash" ]
dd if="$disk" of=/tmp/red1nc-uboot-env-old bs=512 skip=8128 count=1 2>/dev/null
[ "$(sha256sum /tmp/red1nc-uboot-env-old | cut -d ' ' -f 1)" = "$old_hash" ]

echo 0 >"$sys/force_ro"
blockdev --setrw "$disk"
dd if="$candidate" of="$disk" bs=512 seek=8128 count=1 conv=fsync 2>/dev/null
sync
dd if="$disk" of=/tmp/red1nc-uboot-env-readback bs=512 skip=8128 count=1 2>/dev/null
if [ "$(sha256sum /tmp/red1nc-uboot-env-readback | cut -d ' ' -f 1)" != "$new_hash" ]; then
    dd if=/tmp/red1nc-uboot-env-old of="$disk" bs=512 seek=8128 count=1 conv=fsync 2>/dev/null
    sync
    echo 1 >"$sys/force_ro"
    blockdev --setro "$disk"
    echo 'Red1NC environment readback failed; rollback was attempted' >&2
    exit 1
fi
echo 1 >"$sys/force_ro"
blockdev --setro "$disk"
printf 'RED1NC_UBOOT_ENV_READBACK_VERIFIED\n'
