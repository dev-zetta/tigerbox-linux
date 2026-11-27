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
stage_prefix="$here/black1-v17-ram-stage"

"$dtc" -q -I dts -O dtb -o "$dtb" "$here/black1.dts"
rm -f "$stage_prefix.bin" "$stage_prefix.elf" "$stage_prefix.json"
python3 "$archive/artifacts/maskrom-stage2-generic-agent/build.py" "$zimage" "$image" "$dtb" "$stage_prefix"
printf '%s\n' \
    'aed3919aeb07bae9719da74766ef9cbe1497481ebb2a0ab4d74fea58891cf493  '"$dtb" \
    '7b6f06ddbbc5466ccd442e1d638ab70d5f51b4f3bb8db615cc61a81cc102c28e  '"$stage_prefix.bin" |
    sha256sum -c -
