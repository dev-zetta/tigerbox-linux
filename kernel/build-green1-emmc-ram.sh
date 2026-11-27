#!/usr/bin/env bash
set -euo pipefail

here=$(cd -- "$(dirname -- "$0")" && pwd)
source_tree=$(realpath "${TIGERBOX_KERNEL_SOURCE:?Set TIGERBOX_KERNEL_SOURCE to the pinned 6.6 source tree}")
busybox=$(realpath "${TIGERBOX_STATIC_BUSYBOX:?Set TIGERBOX_STATIC_BUSYBOX to a static ARM BusyBox}")
output=$(realpath -m "${1:?Pass an output directory}")
root_probe=${TIGERBOX_ROOT_PROBE:-0}
armbian_boot=${TIGERBOX_ARMBIAN_BOOT:-0}
persistent_boot=${TIGERBOX_PERSISTENT_BOOT:-0}
led_test=${TIGERBOX_LED_TEST:-0}
sn3199_test=${TIGERBOX_SN3199_TEST:-0}
audio_test=${TIGERBOX_AUDIO_TEST:-0}
[[ "$root_probe" == 0 || "$root_probe" == 1 ]]
[[ "$armbian_boot" == 0 || "$armbian_boot" == 1 ]]
[[ "$persistent_boot" == 0 || "$persistent_boot" == 1 ]]
[[ "$led_test" == 0 || "$led_test" == 1 ]]
[[ "$sn3199_test" == 0 || "$sn3199_test" == 1 ]]
[[ "$audio_test" == 0 || "$audio_test" == 1 ]]
if [[ "$led_test" == 1 && "$persistent_boot" != 1 ]]; then
    printf 'TIGERBOX_LED_TEST requires TIGERBOX_PERSISTENT_BOOT=1\n' >&2
    exit 1
fi
if [[ "$sn3199_test" == 1 && "$led_test" != 1 ]]; then
    printf 'TIGERBOX_SN3199_TEST requires TIGERBOX_LED_TEST=1\n' >&2
    exit 1
fi
if [[ "$audio_test" == 1 && "$persistent_boot" != 1 ]]; then
    printf 'TIGERBOX_AUDIO_TEST requires TIGERBOX_PERSISTENT_BOOT=1\n' >&2
    exit 1
fi
if [[ "$persistent_boot" == 1 ]]; then armbian_boot=1; fi
if [[ "$armbian_boot" == 1 ]]; then root_probe=1; fi
test "$(git -C "$source_tree" rev-parse HEAD)" = 8a5430519119dd31a8e4df435eef82d8704f09ef
test "$(sha256sum "$busybox" | cut -d' ' -f1)" = 0a58280553462be5d8064f510a8abceef2610fb549d82f52027bcfc9cbdf9d1d
case ${TIGERBOX_SOURCE_PROFILE:-patched} in
    clean)
        git -C "$source_tree" diff --quiet
        ;;
    patched)
        for patch in panel-factory-reset-preamble rk3126-vop-win0-primary-tigerbox rk3128-vop-zero-dotclock rk312x-dpi-de-polarity; do
            git -C "$source_tree" apply --reverse --check "$here/patches/$patch.patch"
        done
        if [[ ${TIGERBOX_KEEP_DCLK_PARENT:-0} == 1 ]]; then
            git -C "$source_tree" apply --reverse --check "$here/patches/rk3128-vop-keep-parent.patch"
        fi
        ;;
    *)
        printf 'Unknown TIGERBOX_SOURCE_PROFILE\n' >&2
        exit 1
        ;;
esac

mkdir -p "$output"
manifest="$output/initramfs.list"
init_script="$here/initramfs/green1-emmc-init"
if [[ "$armbian_boot" == 1 ]]; then init_script="$here/initramfs/green1-armbian-init"; fi
if [[ "$persistent_boot" == 1 ]]; then init_script="$here/initramfs/green1-armbian-persistent-init"; fi
cat >"$manifest" <<EOF
dir /bin 0755 0 0
dir /dev 0755 0 0
dir /proc 0555 0 0
dir /sys 0555 0 0
dir /tmp 1777 0 0
nod /dev/console 0600 0 0 c 5 1
nod /dev/null 0666 0 0 c 1 3
file /bin/busybox $busybox 0755 0 0
file /init $init_script 0755 0 0
slink /bin/sh busybox 0777 0 0
slink /bin/mount busybox 0777 0 0
slink /bin/uname busybox 0777 0 0
slink /bin/tr busybox 0777 0 0
slink /bin/sleep busybox 0777 0 0
slink /bin/cat busybox 0777 0 0
slink /bin/ls busybox 0777 0 0
slink /bin/dmesg busybox 0777 0 0
slink /bin/grep busybox 0777 0 0
slink /bin/id busybox 0777 0 0
slink /bin/ps busybox 0777 0 0
file /bin/usb-console $here/initramfs/usb-console-emmc 0755 0 0
EOF
if [[ "$armbian_boot" == 1 ]]; then
    cat >>"$manifest" <<EOF
dir /run 0755 0 0
dir /newroot 0755 0 0
EOF
fi

cp "$here/config/green1-emmc-ram.config" "$output/.config"
"$source_tree/scripts/config" --file "$output/.config" --set-str INITRAMFS_SOURCE "$manifest" \
    --set-str LOCALVERSION "${TIGERBOX_EMMC_VERSION:--tigerbox-emmc-test}"
if [[ "$root_probe" == 1 ]]; then
    "$source_tree/scripts/config" --file "$output/.config" --enable CMDLINE_PARTITION --enable EXT4_FS
    if [[ "$armbian_boot" == 1 ]]; then
        feature_symbols=(OVERLAY_FS SHMEM TMPFS TMPFS_XATTR CGROUPS CGROUP_PIDS FHANDLE EPOLL SIGNALFD TIMERFD EVENTFD UNIX98_PTYS INOTIFY_USER NET UNIX INET NETDEVICES IP_MULTICAST PACKET DNOTIFY POSIX_MQUEUE ADVISE_SYSCALLS MEMBARRIER MULTIUSER NAMESPACES UTS_NS IPC_NS PID_NS NET_NS SYSCTL PROC_SYSCTL FILE_LOCKING)
        if [[ "$led_test" == 1 ]]; then
            feature_symbols+=(SECCOMP SECCOMP_FILTER NEW_LEDS LEDS_CLASS LEDS_GPIO GPIO_CDEV)
        fi
        if [[ "$sn3199_test" == 1 ]]; then
            feature_symbols+=(LEDS_IS31FL319X I2C_CHARDEV)
        fi
        if [[ "$audio_test" == 1 ]]; then
            feature_symbols+=(SOUND SND SND_SOC SND_SOC_ROCKCHIP SND_SOC_ROCKCHIP_I2S SND_SOC_RK312X SND_SIMPLE_CARD DMADEVICES PL330_DMA)
        fi
        for symbol in "${feature_symbols[@]}"; do
            "$source_tree/scripts/config" --file "$output/.config" --enable "$symbol"
        done
        tail_dts="$here/dts/green1-armbian-ram-tail.dts"
        if [[ "$persistent_boot" == 1 ]]; then tail_dts="$here/dts/green1-armbian-persistent-tail.dts"; fi
    else
        tail_dts="$here/dts/green1-root-probe-tail.dts"
    fi
    cat "$here/dts/green1-emmc.preprocessed.dts" "$tail_dts" >"$output/green1-root-probe.dts"
    if [[ "$led_test" == 1 ]]; then
        cat "$here/dts/green1-leds-tail.dts" >>"$output/green1-root-probe.dts"
    fi
    if [[ "$sn3199_test" == 1 ]]; then
        cat "$here/dts/green1-sn3199-tail.dts" >>"$output/green1-root-probe.dts"
    fi
    if [[ "$audio_test" == 1 ]]; then
        cat "$here/dts/green1-audio-tail.dts" >>"$output/green1-root-probe.dts"
    fi
    board_dts="$output/green1-root-probe.dts"
else
    board_dts="$here/dts/green1-emmc.preprocessed.dts"
fi
export ARCH=arm CROSS_COMPILE="${CROSS_COMPILE:-arm-none-eabi-}" LOCALVERSION=
export KBUILD_BUILD_USER=tigerbox KBUILD_BUILD_HOST=armv7-builder KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP='Thu Nov 26 00:00:00 UTC 2026'
make -C "$source_tree" O="$output" olddefconfig
for symbol in BLOCK MMC MMC_BLOCK MMC_DW MMC_DW_ROCKCHIP DEVTMPFS_MOUNT PARTITION_ADVANCED MSDOS_PARTITION EFI_PARTITION; do
    grep -qx "CONFIG_$symbol=y" "$output/.config"
done
if [[ "$root_probe" == 1 ]]; then
    for symbol in CMDLINE_PARTITION EXT4_FS; do
        grep -qx "CONFIG_$symbol=y" "$output/.config"
    done
fi
if [[ "$armbian_boot" == 1 ]]; then
    for symbol in "${feature_symbols[@]}"; do
        grep -qx "CONFIG_$symbol=y" "$output/.config"
    done
fi
make -C "$source_tree" O="$output" -j"${JOBS:-16}" zImage Image scripts_dtc
"$output/scripts/dtc/dtc" -I dts -O dtb -o "$output/green1-emmc.dtb" "$board_dts"
sha256sum "$output/arch/arm/boot/zImage" "$output/arch/arm/boot/Image" "$output/green1-emmc.dtb"
