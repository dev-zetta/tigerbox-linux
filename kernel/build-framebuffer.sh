#!/usr/bin/env bash
set -euo pipefail

here=$(cd -- "$(dirname -- "$0")" && pwd)
base="$here/../rk3128-6.6-kernel-agent"
source_tree=$(realpath "${TIGERBOX_KERNEL_SOURCE:-$base/source}")
output=$(realpath -m "${TIGERBOX_FRAMEBUFFER_BUILD:-$here/build}")
board=rk3128-tigerbox-touch-1231-framebuffer

export ARCH=arm CROSS_COMPILE="${CROSS_COMPILE:-arm-linux-gnueabihf-}"
export LOCALVERSION=
export KBUILD_BUILD_USER=tigerbox KBUILD_BUILD_HOST=armv7-builder KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP='Thu Nov 26 00:00:00 UTC 2026'

test "$(git -C "$source_tree" rev-parse HEAD)" = 8a5430519119dd31a8e4df435eef82d8704f09ef
mkdir -p "$output"
manifest="$output/initramfs.list"
sed "s|^file /init .* 0755 0 0$|file /init $here/init 0755 0 0|" \
    "$base/build/initramfs.list" > "$manifest"
printf 'file /bin/usb-console %s 0755 0 0\n' "$(realpath "$here/../../init")" >> "$manifest"
if [[ -n ${TIGERBOX_LCD_TEST_TOOL:-} ]]; then
    printf 'file /bin/lcd-kms-test %s 0755 0 0\n' "$(realpath -e "$TIGERBOX_LCD_TEST_TOOL")" >> "$manifest"
fi

make -C "$source_tree" O="$output" KCONFIG_ALLCONFIG="$base/ram-boot.config" allnoconfig
config="$output/.config"
"$source_tree/scripts/config" --file "$config" \
    --set-str INITRAMFS_SOURCE "$manifest" \
    --set-str LOCALVERSION "${TIGERBOX_FRAMEBUFFER_VERSION:--tigerbox-framebuffer}" \
    --disable LOCALVERSION_AUTO --disable ARM_ATAG_DTB_COMPAT --disable WERROR
required=(
    PWM PWM_ROCKCHIP BACKLIGHT_CLASS_DEVICE BACKLIGHT_PWM
    VT VT_CONSOLE FB DRM DRM_FBDEV_EMULATION FRAMEBUFFER_CONSOLE
    DRM_ROCKCHIP ROCKCHIP_VOP ROCKCHIP_RGB DRM_PANEL_SIMPLE
    PHY_ROCKCHIP_INNO_DSIDPHY ROCKCHIP_PM_DOMAINS IOMMU_SUPPORT ROCKCHIP_IOMMU
    SPI SPI_MASTER SPI_GPIO I2C I2C_RK3X MFD_RK808 REGULATOR_RK808
    RESET_CONTROLLER GPIO_ROCKCHIP POSIX_TIMERS CMA DMA_CMA DEBUG_FS USB_G_SERIAL
)
for option in "${required[@]}"; do
    "$source_tree/scripts/config" --file "$config" --enable "$option"
done
if [[ ${TIGERBOX_LCD_DIAGNOSTIC:-0} == 1 ]]; then
    "$source_tree/scripts/config" --file "$config" \
        --enable COMPAT_32BIT_TIME --enable DEVMEM
fi
make -C "$source_tree" O="$output" olddefconfig

for option in "${required[@]}"; do
    grep -qx "CONFIG_${option}=y" "$config" || { printf 'Missing option: %s\n' "$option" >&2; exit 1; }
done
if [[ ${TIGERBOX_LCD_DIAGNOSTIC:-0} == 1 ]]; then
    for option in COMPAT_32BIT_TIME DEVMEM; do
        grep -qx "CONFIG_${option}=y" "$config" || { printf 'Missing diagnostic option: %s\n' "$option" >&2; exit 1; }
    done
fi
for option in BLOCK MMC MTD NVMEM MODULES USB_STORAGE USB_MASS_STORAGE; do
    if grep -Eq "^CONFIG_${option}=" "$config"; then
        printf 'Unexpected option enabled: %s\n' "$option" >&2
        exit 1
    fi
done

make -C "$source_tree" O="$output" -j"${JOBS:-16}" zImage Image scripts_dtc
if [[ ${1:-} == --kernel-only ]]; then exit 0; fi

rockchip_dts="$source_tree/arch/arm/boot/dts/rockchip"
for panel_profile in 0 1; do
    variant="$output/$board-$panel_profile"
    "${CROSS_COMPILE}gcc" -E -P -nostdinc -undef -D__DTS__ -x assembler-with-cpp \
        -DTIGERBOX_PANEL_SENSE="$panel_profile" \
        -I "$source_tree/include" -I "$rockchip_dts" -I "$here/../kernel-6.6-backlight" \
        -I "$here/../kernel-6.6-tigerbox-dt" "$here/$board.dts" > "$variant.preprocessed.dts"
    "$output/scripts/dtc/dtc" -I dts -O dtb -o "$variant.dtb" "$variant.preprocessed.dts"
done
