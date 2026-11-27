#!/bin/sh
# Replace only Black1's backed-up Android boot partition payload.
set -eu

DEVICE=/dev/mmcblk0
CID=15010038475446345206c14ff47e97e3
ORIGINAL_BOOT=e5889ef01ce8c6cf12264be673cd6bda00e052fedbd1169a0da1d1e1868cca78
SIGNED_UBOOT=1f224a6a88b81da472e835244ddf91c0f5089d82568fa144b1c1a41aee315483
RESOURCE=f7340807b4a3ef4d3c7c3a3ab616105fd1d0efc83abb6510c4e422e01a1faa24
NEW_IMAGE=86247c9de47132d7fb7678faf5222a7f6261a76dcc9f44dcf8d21ccade7dfcee
STAGED=/tmp/black1-bootrk.img

hash_lba() { dd if="$DEVICE" bs=512 skip="$1" count="$2" 2>/dev/null | sha256sum | cut -d ' ' -f 1; }
protect() { blockdev --setro "$DEVICE" || :; echo 1 > /sys/block/mmcblk0/force_ro || :; }
trap protect EXIT INT TERM

test "$(cat /sys/class/block/mmcblk0/device/cid)" = "$CID"
test "$(cat /sys/block/mmcblk0/size)" = 15269888
test "$(cat /sys/block/mmcblk0/force_ro)" = 1
test "$(blockdev --getro "$DEVICE")" = 1
if grep -q '^/dev/mmcblk0' /proc/mounts; then echo 'eMMC is mounted' >&2; exit 1; fi
test "$(hash_lba 90112 40960)" = "$ORIGINAL_BOOT"
test "$(hash_lba 16384 8192)" = "$SIGNED_UBOOT"
test "$(hash_lba 32768 8192)" = "$RESOURCE"
test "$(wc -c < "$STAGED")" = 5505024
test "$(sha256sum "$STAGED" | cut -d ' ' -f 1)" = "$NEW_IMAGE"

echo 0 > /sys/block/mmcblk0/force_ro
blockdev --setrw "$DEVICE"
dd if="$STAGED" of="$DEVICE" bs=512 seek=90112 count=10752 2>&1
sync
test "$(hash_lba 90112 10752)" = "$NEW_IMAGE"
test "$(hash_lba 16384 8192)" = "$SIGNED_UBOOT"
test "$(hash_lba 32768 8192)" = "$RESOURCE"
protect
test "$(cat /sys/block/mmcblk0/force_ro)" = 1
test "$(blockdev --getro "$DEVICE")" = 1
echo BLACK1_BOOTRK_WRITE_VERIFIED
