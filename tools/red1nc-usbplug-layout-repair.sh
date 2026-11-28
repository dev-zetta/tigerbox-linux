#!/usr/bin/env bash
# Repair Red1NC's Fastboot layout through the RAM USBplug only after a full
# first-32-MiB fingerprint check. This writes exactly raw LBA 8128..8193.
set -euo pipefail

repo_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
workspace_root=$(CDPATH= cd -- "$repo_root/.." && pwd)
usb_port=${RED1NC_USB_PORT:-/sys/bus/usb/devices/1-1}
[[ "$usb_port" =~ ^/sys/bus/usb/devices/[0-9]+-[0-9]+$ ]] || {
    echo "Expected a direct PC USB port: $usb_port" >&2
    exit 2
}
xrock="$workspace_root/.tigerbox-ram-build.NhuKs2/xrock-50effcef229a7e8ff85fde916e635cdd58fe8c09/xrock"
interval="$repo_root/boot/red1nc/armbian-v17/red1nc-fastboot-layout-lba8128-8193.bin"
stock="$repo_root/tmp/red1nc/stock-first32m.img"
expected_stock=ccbe8b9dc01061c586246453ad1aa87ff90f3b4b8c0294122fb61a62c88675c2
expected_interval=9df24760470209b919371f6076e9aa2c407459e12fb8b42a69235721cd0ad397
expected_before=b8dc6d0116865c09fbd4ce1d10fc5d0e3ccb9c76057923a03b0ddc93d3381c87
expected_after=7d8353d7a1f0698ff42c135819e992e5e684b54a986e1083452005e74ce6d23a
stamp=$(date -u +%Y%m%dT%H%M%SZ)-$$
prefix="$repo_root/tmp/red1nc/usbplug-layout-$stamp"

hash_file() { sha256sum "$1" | cut -d ' ' -f 1; }
check_mode() {
    [[ -r "$usb_port/devnum" && -r "$usb_port/product" &&
       $(cat "$usb_port/idVendor" 2>/dev/null) == 2207 &&
       $(cat "$usb_port/idProduct" 2>/dev/null) == 310c &&
       $(cat "$usb_port/product" 2>/dev/null) == USB-MSC ]]
}
read_range() {
    local lba=$1 count=$2 output=$3
    timeout 35s "$xrock" flash read "$lba" "$count" "$output" >"$output.log" 2>&1
    [[ $(stat -c %s "$output") == $((count * 512)) ]] || {
        echo "Short read at LBA $lba; see $output.log" >&2
        exit 3
    }
}

[[ -x "$xrock" && -r "$interval" && -r "$stock" ]]
[[ $(stat -c %s "$stock") == 33554432 && $(hash_file "$stock") == "$expected_stock" ]]
[[ $(stat -c %s "$interval") == 33792 && $(hash_file "$interval") == "$expected_interval" ]]
check_mode || { echo "Expected one Red1NC RAM USBplug on $usb_port" >&2; exit 2; }
rockchip_count=0
for device in /sys/bus/usb/devices/*; do
    if [[ -r "$device/idVendor" && -r "$device/idProduct" ]] &&
       [[ $(<"$device/idVendor") == 2207 && $(<"$device/idProduct") == 310c ]]; then
        rockchip_count=$((rockchip_count + 1))
    fi
done
[[ $rockchip_count == 1 ]] || { echo "Expected exactly one Rockchip USB device" >&2; exit 2; }

read_range 0 65536 "$prefix.before.img"
[[ $(hash_file "$prefix.before.img") == "$expected_before" ]] || {
    echo "Red1NC first-32-MiB fingerprint differs; no write made" >&2
    exit 4
}
check_mode || { echo "USBplug disappeared before write; no write made" >&2; exit 4; }
echo "Red1NC prewrite first 32 MiB matched; writing 66 sectors at raw LBA 8128"
timeout 15s "$xrock" flash write 8128 "$interval" >"$prefix.write.log" 2>&1
if grep -Eiq 'Failed to|error' "$prefix.write.log"; then
    echo "USBplug reported write error; inspect $prefix.write.log" >&2
    exit 5
fi
read_range 8128 66 "$prefix.interval-readback.bin"
[[ $(hash_file "$prefix.interval-readback.bin") == "$expected_interval" ]] || {
    echo "Layout interval readback mismatch; no reboot should be attempted" >&2
    exit 6
}
read_range 0 65536 "$prefix.after.img"
[[ $(hash_file "$prefix.after.img") == "$expected_after" ]] || {
    echo "Full first-32-MiB readback mismatch; no reboot should be attempted" >&2
    exit 7
}
echo "RED1NC_LAYOUT_VERIFIED: changed only LBA 8128 and 8192..8193; signed IDB and U-Boot unchanged"
echo "Evidence prefix: $prefix"
