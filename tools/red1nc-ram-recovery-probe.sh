#!/usr/bin/env bash
# One fresh-connection RAM-only Red1NC probe. Does not read or write eMMC.
# Keep xrock's normal control-transfer timeout; an earlier LD_PRELOAD wrapper
# forced five seconds and timed out on the final block of two different images.
set -euo pipefail

repo_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
workspace_root=$(CDPATH= cd -- "$repo_root/.." && pwd)
usb_port=${RED1NC_USB_PORT:?Set RED1NC_USB_PORT to the sysfs path of the newly identified Red1NC connection}
[[ "$usb_port" =~ ^/sys/bus/usb/devices/[0-9]+(-[0-9]+(\.[0-9]+)*)?$ ]] || {
    echo "Invalid USB sysfs port: $usb_port" >&2
    exit 2
}
xrock="$workspace_root/.tigerbox-ram-build.NhuKs2/xrock-50effcef229a7e8ff85fde916e635cdd58fe8c09/xrock"
ddr="$workspace_root/.tigerbox-uboot-prototype/rkbin/bin/rk31/rk3128_ddr_300MHz_v2.12.bin"
mode=${1:-linux}
case "$mode" in
    linux)
        stage="$repo_root/boot/red1nc/ram-audio-v17/red1nc-v17-ram-stage.bin"
        stage_sha=2cfd272e2a1178a6af5b518e9d838b61d6a5180ebeeeadf7c0280f52e0dda530
        stage_bytes=4270420
        ;;
    linux-small)
        # Previously verified Green1 v7 RAM build. Its Green1 CID guard stops
        # before any Red1NC eMMC mount and exposes the USB shell; <4 MiB.
        stage="$workspace_root/linux-6.18-ram-boot/evidence/armbian-pid1-2026-11-27/green1-armbian-ram-v7.bin"
        stage_sha=96e5bfe77a0f86c3865d9f469eee94a4977513c9f00aed18ab1f6c4429bc7388
        stage_bytes=4021774
        ;;
    usbplug)
        stage="$workspace_root/.tigerbox-uboot-prototype/rkbin/bin/rk31/rk3128_usbplug_v2.63.bin"
        stage_sha=393045f777b32402a9e3cef2a99345c633479a9fb31d02ddeb0d25e5f4f385c8
        stage_bytes=89952
        ;;
    *) echo "usage: $0 [linux|linux-small|usbplug]" >&2; exit 2 ;;
esac
log="$repo_root/tmp/red1nc/recovery-ram-$mode-$(date -u +%Y%m%dT%H%M%SZ).log"
probe=${RED1NC_TRANSFER_PROBE:-}
if [[ -n "$probe" ]]; then
    [[ "$probe" == "$repo_root/tmp/red1nc/xrock-transfer-observe.so" && -r "$probe" ]] || {
        echo "Expected the local transfer observer at $repo_root/tmp/red1nc/xrock-transfer-observe.so" >&2
        exit 2
    }
fi

check_usb() {
    [[ -r "$usb_port/devnum" &&
       $(cat "$usb_port/idVendor" 2>/dev/null) == 2207 &&
       $(cat "$usb_port/idProduct" 2>/dev/null) == 310c ]]
}

[[ -x "$xrock" && -r "$ddr" && -r "$stage" ]]
[[ $(sha256sum "$ddr" | cut -d ' ' -f 1) == 5eb64db4c1f488b3ac0ba1193c8dbd549678bc003c7941578de81181c8b4afe4 ]]
[[ $(sha256sum "$stage" | cut -d ' ' -f 1) == "$stage_sha" ]]
[[ $(stat -c %s "$stage") == "$stage_bytes" ]]
check_usb || { echo "Expected Rockchip 2207:310c on $usb_port" >&2; exit 2; }
rockchip_count=0
for device in /sys/bus/usb/devices/*; do
    if [[ -r "$device/idVendor" && -r "$device/idProduct" ]] && \
       [[ $(<"$device/idVendor") == 2207 && $(<"$device/idProduct") == 310c ]]; then
        rockchip_count=$((rockchip_count + 1))
    fi
done
[[ $rockchip_count == 1 ]] || { echo "Expected exactly one Rockchip USB device" >&2; exit 2; }
before=$(cat "$usb_port/devnum")
version=$(tr -d '[:space:]' <"$usb_port/version")

echo "RAM-only Red1NC $mode probe: USB devnum $before, version $version; log $log"
case "$version" in
    2.00)
        maskrom_devnum=$before
        ;;
    2.01)
        if ! timeout 8s "$xrock" reset maskrom >"$log" 2>&1; then
            cat "$log"
            echo "MaskROM software reset failed; stop without another USB command" >&2
            exit 3
        fi
        maskrom_devnum=
        for ((i=0; i<40; i++)); do
            if check_usb && [[ $(tr -d '[:space:]' <"$usb_port/version" 2>/dev/null) == 2.00 ]]; then
                candidate=$(cat "$usb_port/devnum" 2>/dev/null || true)
                if [[ -n "$candidate" && "$candidate" != "$before" ]]; then
                    maskrom_devnum=$candidate
                    break
                fi
            fi
            sleep 0.25
        done
        if [[ -z "$maskrom_devnum" ]]; then
            echo "MaskROM did not re-enumerate on $usb_port; stop" >&2
            exit 4
        fi
        ;;
    *) echo "Unexpected Rockchip USB version $version; stop" >&2; exit 2 ;;
esac

upload=("$xrock")
if [[ -n "$probe" ]]; then upload=(env LD_PRELOAD="$probe" "$xrock"); fi
if ! timeout 70s "${upload[@]}" extra maskrom \
    --rc4 on --sram "$ddr" --delay 1000 --dram "$stage" --delay 500 >>"$log" 2>&1; then
    cat "$log"
    echo "Bounded RAM upload failed; do not infer a Linux boot" >&2
    exit 5
fi
cat "$log"

for ((i=0; i<80; i++)); do
    if [[ "$mode" == linux* ]]; then
        if [[ $(cat "$usb_port/idVendor" 2>/dev/null) == 0525 &&
              $(cat "$usb_port/idProduct" 2>/dev/null) == a4a7 ]]; then
            echo "Linux USB gadget appeared on $usb_port; verify Red1NC CID before reading eMMC"
            exit 0
        fi
    elif check_usb; then
        candidate=$(cat "$usb_port/devnum" 2>/dev/null || true)
        if [[ -n "$candidate" && "$candidate" != "$maskrom_devnum" ]]; then
            echo "USBplug re-enumerated Rockchip USB on $usb_port; try one read-only sector request"
            exit 0
        fi
    fi
    sleep 0.25
done
echo "xrock exited zero, but $mode USB did not appear; transfer completion is unverified; stop" >&2
exit 8
