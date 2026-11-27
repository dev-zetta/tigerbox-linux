#!/bin/sh
# Rebuild Black1's RAM-only stage from the pinned Green1 v17 kernel build.
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$here/../../.." && pwd)
archive="$repo/../linux-6.18-ram-boot"
dtc="$archive/evidence/armbian-pid1-2026-11-27/v17-audio-build/scripts/dtc/dtc"
zimage="$repo/boot/green1/armbian-v17-audio/kernel-zImage"
image="$archive/evidence/armbian-pid1-2026-11-27/v17-audio-build/arch/arm/boot/Image"
dtb="$here/black1.dtb"
stage="$here/black1-v17-ram-stage.bin"

"$dtc" -q -I dts -O dtb -o "$dtb" "$here/black1.dts"
bash "$archive/tools/build-maskrom-stage2.sh" "$zimage" "$image" "$dtb" "$stage"
printf '%s\n' \
    'aed3919aeb07bae9719da74766ef9cbe1497481ebb2a0ab4d74fea58891cf493  '"$dtb" \
    'ec21f0ada54b1df0266fe0a172cc778e84ee8518050cf95170a5674c94215a88  '"$stage" |
    sha256sum -c -
