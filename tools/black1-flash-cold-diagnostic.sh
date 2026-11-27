#!/bin/sh
# Write only Black1's diagnostic tail, factory-shaped resource, and U-Boot environment.
set -eu

DEVICE=/dev/mmcblk0
CID=15010038475446345206c14ff47e97e3
STOCK_ENV=831de6dcbee70e367d20a5641b93cc63bf4637c7b28585e7c8572712f43ae275
SIGNED_UBOOT=1f224a6a88b81da472e835244ddf91c0f5089d82568fa144b1c1a41aee315483
STOCK_RESOURCE=3a2597af60d76c3df252d4a0fd6b229d0825b19a7a6a20dca981c71deef2d30c
NEW_TAIL=cf31bce1bbfedf9ac71f5aacc87cd4e993a3ce85203c3a9713965d695251fa54
NEW_RESOURCE=f7340807b4a3ef4d3c7c3a3ab616105fd1d0efc83abb6510c4e422e01a1faa24
NEW_ENV=7ae2de54ed3824dc126281bffdaefca4d51750a5142b3de5933eddf046491d9c

hash_file() { sha256sum "$1" | cut -d ' ' -f 1; }
hash_lba() { dd if="$DEVICE" bs=512 skip="$1" count="$2" 2>/dev/null | sha256sum | cut -d ' ' -f 1; }
protect() { blockdev --setro "$DEVICE" || :; echo 1 > /sys/block/mmcblk0/force_ro || :; }
trap protect EXIT INT TERM

test "$(cat /sys/class/block/mmcblk0/device/cid)" = "$CID"
test "$(cat /sys/block/mmcblk0/size)" = 15269888
test "$(cat /sys/block/mmcblk0/force_ro)" = 1
test "$(blockdev --getro "$DEVICE")" = 1
if grep -q '^/dev/mmcblk0' /proc/mounts; then echo 'eMMC is mounted' >&2; exit 1; fi
test "$(hash_lba 8128 1)" = "$STOCK_ENV"
test "$(hash_lba 16384 8192)" = "$SIGNED_UBOOT"
test "$(hash_lba 32768 8192)" = "$STOCK_RESOURCE"
test "$(wc -c < /tmp/black1-cold-tail.img)" = 8388608
test "$(wc -c < /tmp/black1-cold-resource.img)" = 4194304
test "$(wc -c < /tmp/black1-cold-env.bin)" = 512
test "$(hash_file /tmp/black1-cold-tail.img)" = "$NEW_TAIL"
test "$(hash_file /tmp/black1-cold-resource.img)" = "$NEW_RESOURCE"
test "$(hash_file /tmp/black1-cold-env.bin)" = "$NEW_ENV"

echo 0 > /sys/block/mmcblk0/force_ro
blockdev --setrw "$DEVICE"
dd if=/tmp/black1-cold-tail.img of="$DEVICE" bs=512 seek=15253504 count=16384 2>&1
sync
test "$(hash_lba 15253504 16384)" = "$NEW_TAIL"
echo 'BLACK1_TAIL_VERIFIED'
dd if=/tmp/black1-cold-resource.img of="$DEVICE" bs=512 seek=32768 count=8192 2>&1
sync
test "$(hash_lba 32768 8192)" = "$NEW_RESOURCE"
echo 'BLACK1_RESOURCE_VERIFIED'
dd if=/tmp/black1-cold-env.bin of="$DEVICE" bs=512 seek=8128 count=1 2>&1
sync
test "$(hash_lba 8128 1)" = "$NEW_ENV"
test "$(hash_lba 16384 8192)" = "$SIGNED_UBOOT"
echo 'BLACK1_ENV_AND_SIGNED_UBOOT_VERIFIED'
protect
test "$(cat /sys/block/mmcblk0/force_ro)" = 1
test "$(blockdev --getro "$DEVICE")" = 1
echo 'BLACK1_COLD_FLASH_OK'
