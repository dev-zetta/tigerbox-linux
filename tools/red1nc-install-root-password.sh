#!/bin/busybox sh
# Install the private fleet root hash into Red1NC's existing ext4 root.
# Run only from the CID-stopped RAM diagnostic shell, never from Armbian itself.
set -eu

disk=/dev/mmcblk0
partition=/dev/mmcblk0p2
sys=/sys/block/mmcblk0
hashfile=/tmp/red1nc-root-hash
mountpoint=/tmp/red1nc-root

[ "$(cat "$sys/device/cid")" = 15010038475446345206de9c4852a773 ]
[ "$(cat "$sys/size")" = 15269888 ]
[ "$(cat "$sys/mmcblk0p2/start")" = 32768 ]
[ "$(cat "$sys/mmcblk0p2/size")" = 15220736 ]
[ "$(cat "$sys/mmcblk0p3/start")" = 15253504 ]
[ "$(cat "$sys/mmcblk0p3/size")" = 16384 ]
[ -f "$hashfile" ] && [ "$(wc -c <"$hashfile")" -lt 200 ]
grep -Eq '^\$6\$[./0-9A-Za-z]+\$[./0-9A-Za-z]+$' "$hashfile"

uuid=$(dd if="$partition" bs=512 skip=2 count=1 2>/dev/null |
    dd bs=1 skip=104 count=16 2>/dev/null | hexdump -v -e '1/1 "%02x"')
[ "$uuid" = f62d9d2cb89346f9aa32e88eb95437ee ]
! grep -q "^$partition " /proc/mounts

cleanup() {
    sync
    umount "$mountpoint" 2>/dev/null || true
    echo 1 >"$sys/force_ro" 2>/dev/null || true
    blockdev --setro "$disk" 2>/dev/null || true
    rm -f "$hashfile" /tmp/red1nc-shadow-before
}
trap cleanup EXIT

echo 0 >"$sys/force_ro"
blockdev --setrw "$disk"
blockdev --setrw "$partition"
mkdir -p "$mountpoint"
mount -t ext4 -o rw,noatime "$partition" "$mountpoint"

shadow="$mountpoint/etc/shadow"
[ -f "$shadow" ] && [ -d "$mountpoint/var/log/tigerbox" ]
awk -F: '$1=="root" { n++; if (NF!=9) exit 1 } END { exit n!=1 }' "$shadow"
cp -p "$shadow" /tmp/red1nc-shadow-before
awk -F: 'BEGIN { OFS=":"; if ((getline hash < "/tmp/red1nc-root-hash") != 1) exit 1; close("/tmp/red1nc-root-hash") } $1=="root" { $2=hash } { print }' \
    /tmp/red1nc-shadow-before >"$mountpoint/etc/.shadow-tigerbox-new"
chown 0:42 "$mountpoint/etc/.shadow-tigerbox-new"
chmod 640 "$mountpoint/etc/.shadow-tigerbox-new"
mv "$mountpoint/etc/.shadow-tigerbox-new" "$shadow"
awk -F: 'BEGIN { if ((getline hash < "/tmp/red1nc-root-hash") != 1) exit 1; close("/tmp/red1nc-root-hash") } $1=="root" { if ($2==hash) good++ } END { exit good!=1 }' "$shadow"
rm -f "$mountpoint/root/.not_logged_in_yet"
printf 'Red1NC root password provisioned on the existing filesystem; no password stored in this log.\n' \
    >>"$mountpoint/var/log/tigerbox/provisioning.txt"
sync
umount "$mountpoint"
echo 1 >"$sys/force_ro"
blockdev --setro "$disk"
rm -f "$hashfile" /tmp/red1nc-shadow-before
trap - EXIT
printf 'RED1NC_ROOT_PASSWORD_VERIFIED\n'
