#!/bin/sh
# Install only the prepared Red1NC Armbian boot tail and relocated resource.
set -eu
disk=/dev/mmcblk0
sys=/sys/block/mmcblk0
cid=15010038475446345206de9c4852a773
expected_uboot=1f224a6a88b81da472e835244ddf91c0f5089d82568fa144b1c1a41aee315483
expected_stock_parameter=a9269a49ab0ce79ce68fa4278905cdb6aec0d89bab370e714fd208ca85cd34c5
expected_stock_env=831de6dcbee70e367d20a5641b93cc63bf4637c7b28585e7c8572712f43ae275
expected_tail=8af9103e12dd49c35f984e653545b1284ecb9a650b065b73bfc947ae2f867ae1
expected_resource=3029cbad67136250d14affac15cc761b156e81337ed27e65664edf3aca133645
hash_file() { sha256sum "$1" | cut -d ' ' -f 1; }
hash_uboot() { dd if="$disk" bs=1M skip=8 count=4 2>/dev/null | sha256sum | cut -d ' ' -f 1; }
hash_stock_parameter() { dd if="$disk" bs=512 skip=8192 count=8 2>/dev/null | sha256sum | cut -d ' ' -f 1; }
hash_stock_env() { dd if="$disk" bs=512 skip=8128 count=1 2>/dev/null | sha256sum | cut -d ' ' -f 1; }
hash_tail() { dd if=/dev/mmcblk0p3 bs=1M count=8 2>/dev/null | sha256sum | cut -d ' ' -f 1; }
hash_resource() { dd if="$disk" bs=1M skip=12 count=4 2>/dev/null | sha256sum | cut -d ' ' -f 1; }
[ "$(cat "$sys/device/cid")" = "$cid" ]
[ "$(cat "$sys/size")" = 15269888 ]
[ "$(cat "$sys/mmcblk0p2/start")" = 32768 ]
[ "$(cat "$sys/mmcblk0p2/size")" = 15220736 ]
[ "$(cat "$sys/mmcblk0p3/start")" = 15253504 ]
[ "$(cat "$sys/mmcblk0p3/size")" = 16384 ]
[ "$(hash_uboot)" = "$expected_uboot" ]
[ "$(hash_stock_parameter)" = "$expected_stock_parameter" ]
[ "$(hash_stock_env)" = "$expected_stock_env" ]
[ "$(hash_file /tmp/red1nc-armbian-tail.img)" = "$expected_tail" ]
[ "$(hash_file /tmp/red1nc-armbian-resource.img)" = "$expected_resource" ]
trap 'echo 1 >"$sys/force_ro"' EXIT
echo 0 >"$sys/force_ro"
blockdev --setrw "$disk"
blockdev --setrw /dev/mmcblk0p3
dd if=/tmp/red1nc-armbian-tail.img of=/dev/mmcblk0p3 bs=1M count=8 conv=fsync
sync
[ "$(hash_tail)" = "$expected_tail" ]
echo RED1NC_TAIL_VERIFIED
dd if=/tmp/red1nc-armbian-resource.img of="$disk" bs=1M seek=12 count=4 conv=fsync
sync
[ "$(hash_resource)" = "$expected_resource" ]
[ "$(hash_uboot)" = "$expected_uboot" ]
[ "$(hash_stock_parameter)" = "$expected_stock_parameter" ]
[ "$(hash_stock_env)" = "$expected_stock_env" ]
echo RED1NC_BOOT_REGIONS_VERIFIED
