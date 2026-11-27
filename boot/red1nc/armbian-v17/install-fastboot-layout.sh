#!/bin/sh
# Switch the identified Red1NC to Green1's Armbian layout with Fastboot fallback.
set -eu
disk=/dev/mmcblk0
sys=/sys/block/mmcblk0
hash_range() { dd if="$disk" bs=512 skip="$1" count="$2" 2>/dev/null | sha256sum | cut -d ' ' -f 1; }
hash_uboot() { dd if="$disk" bs=1M skip=8 count=4 2>/dev/null | sha256sum | cut -d ' ' -f 1; }
[ "$(cat "$sys/device/cid")" = 15010038475446345206de9c4852a773 ]
[ "$(cat "$sys/size")" = 15269888 ]
[ "$(hash_uboot)" = 1f224a6a88b81da472e835244ddf91c0f5089d82568fa144b1c1a41aee315483 ]
[ "$(hash_range 8192 8)" = a9269a49ab0ce79ce68fa4278905cdb6aec0d89bab370e714fd208ca85cd34c5 ]
[ "$(hash_range 8128 1)" = 831de6dcbee70e367d20a5641b93cc63bf4637c7b28585e7c8572712f43ae275 ]
[ "$(hash_range 24576 8192)" = 3029cbad67136250d14affac15cc761b156e81337ed27e65664edf3aca133645 ]
[ "$(hash_range 15253504 16384)" = 8af9103e12dd49c35f984e653545b1284ecb9a650b065b73bfc947ae2f867ae1 ]
[ "$(sha256sum /tmp/red1nc-armbian-parameter.bin | cut -d ' ' -f 1)" = ac18add013995f2f4e1ff2c1dde5325c6ec8abc59fdb6dca08e91accd23abea0 ]
[ "$(sha256sum /tmp/red1nc-fastboot-entry-env.bin | cut -d ' ' -f 1)" = cbaf360a432e262a1ee96bc39f0332c267b8774a8bf5dec03351d67cd9db7599 ]
trap 'echo 1 >"$sys/force_ro"' EXIT
echo 0 >"$sys/force_ro"
blockdev --setrw "$disk"
dd if=/tmp/red1nc-armbian-parameter.bin of="$disk" bs=512 seek=8192 count=2 conv=fsync
sync
[ "$(hash_range 8192 2)" = ac18add013995f2f4e1ff2c1dde5325c6ec8abc59fdb6dca08e91accd23abea0 ]
echo RED1NC_PARAMETER_VERIFIED
dd if=/tmp/red1nc-fastboot-entry-env.bin of="$disk" bs=512 seek=8128 count=1 conv=fsync
sync
[ "$(hash_range 8128 1)" = cbaf360a432e262a1ee96bc39f0332c267b8774a8bf5dec03351d67cd9db7599 ]
[ "$(hash_uboot)" = 1f224a6a88b81da472e835244ddf91c0f5089d82568fa144b1c1a41aee315483 ]
[ "$(hash_range 24576 8192)" = 3029cbad67136250d14affac15cc761b156e81337ed27e65664edf3aca133645 ]
[ "$(hash_range 15253504 16384)" = 8af9103e12dd49c35f984e653545b1284ecb9a650b065b73bfc947ae2f867ae1 ]
echo RED1NC_FASTBOOT_LAYOUT_VERIFIED
