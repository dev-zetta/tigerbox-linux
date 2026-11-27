#!/bin/sh
# Replace only Black1's failed cold-boot preboot sector with a Fastboot fallback.
set -eu

DEVICE=/dev/mmcblk0
CID=15010038475446345206c14ff47e97e3
CURRENT_ENV=afdb6fe9e4cefed95bdc689bba2e1b0d93e0ee7b589f43cdf3b9c73b41613af7
SIGNED_UBOOT=1f224a6a88b81da472e835244ddf91c0f5089d82568fa144b1c1a41aee315483
RESOURCE=f7340807b4a3ef4d3c7c3a3ab616105fd1d0efc83abb6510c4e422e01a1faa24
FASTBOOT_ENV=925ee22366d1217026dcde91532c06fbedb629201d2ce0d7bf6a4b3bc7ab3767
STAGED=/tmp/black1-fastboot-env.bin

hash_lba() { dd if="$DEVICE" bs=512 skip="$1" count="$2" 2>/dev/null | sha256sum | cut -d ' ' -f 1; }
protect() { blockdev --setro "$DEVICE" || :; echo 1 > /sys/block/mmcblk0/force_ro || :; }
trap protect EXIT INT TERM

test "$(cat /sys/class/block/mmcblk0/device/cid)" = "$CID"
test "$(cat /sys/block/mmcblk0/size)" = 15269888
test "$(cat /sys/block/mmcblk0/force_ro)" = 1
test "$(blockdev --getro "$DEVICE")" = 1
if grep -q '^/dev/mmcblk0' /proc/mounts; then echo 'eMMC is mounted' >&2; exit 1; fi
test "$(hash_lba 8128 1)" = "$CURRENT_ENV"
test "$(hash_lba 16384 8192)" = "$SIGNED_UBOOT"
test "$(hash_lba 32768 8192)" = "$RESOURCE"
test "$(wc -c < "$STAGED")" = 512
test "$(sha256sum "$STAGED" | cut -d ' ' -f 1)" = "$FASTBOOT_ENV"

echo 0 > /sys/block/mmcblk0/force_ro
blockdev --setrw "$DEVICE"
dd if="$STAGED" of="$DEVICE" bs=512 seek=8128 count=1 2>&1
sync
test "$(hash_lba 8128 1)" = "$FASTBOOT_ENV"
test "$(hash_lba 16384 8192)" = "$SIGNED_UBOOT"
protect
test "$(cat /sys/block/mmcblk0/force_ro)" = 1
test "$(blockdev --getro "$DEVICE")" = 1
echo BLACK1_FASTBOOT_ENV_VERIFIED
