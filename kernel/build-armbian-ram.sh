#!/usr/bin/env bash
set -euo pipefail

here=$(cd -- "$(dirname -- "$0")" && pwd)
source_tree="${TIGERBOX_KERNEL_SOURCE:-$here/../rk3128-6.6-kernel-agent/source}"
output=$(realpath -m -- "${1:?Pass an output directory}")
export ARCH=arm CROSS_COMPILE="${CROSS_COMPILE:-arm-linux-gnueabihf-}" LOCALVERSION=
export KBUILD_BUILD_USER=tigerbox KBUILD_BUILD_HOST=armv7-builder KBUILD_BUILD_VERSION=1
test "$(git -C "$source_tree" rev-parse HEAD)" = 8a5430519119dd31a8e4df435eef82d8704f09ef

mkdir -p "$output"
cp "$here/../kernel-6.6-framebuffer/build/.config" "$output/.config"
config="$source_tree/scripts/config"
"$config" --file "$output/.config" --set-str INITRAMFS_SOURCE '' \
    --set-str LOCALVERSION -tigerbox-armbian-ram --set-val MMC_BLOCK_MINORS 16
required=(
    BLOCK MMC MMC_BLOCK MMC_DW MMC_DW_ROCKCHIP PARTITION_ADVANCED CMDLINE_PARTITION EXT4_FS
    OVERLAY_FS SHMEM TMPFS TMPFS_XATTR DEVTMPFS_MOUNT
    CGROUPS CGROUP_PIDS FHANDLE EPOLL SIGNALFD TIMERFD EVENTFD UNIX98_PTYS INOTIFY_USER
    NET UNIX INET DNOTIFY POSIX_MQUEUE SYSFS PROC_FS
    COMPAT_32BIT_TIME ADVISE_SYSCALLS MEMBARRIER
)
for symbol in "${required[@]}"; do "$config" --file "$output/.config" --enable "$symbol"; done
make -C "$source_tree" O="$output" olddefconfig
for symbol in "${required[@]}"; do
    grep -qx "CONFIG_$symbol=y" "$output/.config" || { printf 'Missing %s\n' "$symbol" >&2; exit 1; }
done
make -C "$source_tree" O="$output" -j"${JOBS:-16}" zImage Image
