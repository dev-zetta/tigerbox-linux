#!/bin/sh
# Package the known Green1 v17 kernel and 26 MHz Linux DTB for a RAM-only Red1NC comparison.
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$here/../../.." && pwd)
archive="$repo/../linux-6.18-ram-boot"
zimage="$repo/boot/green1/armbian-v17-audio/kernel-zImage"
image="$archive/evidence/armbian-pid1-2026-11-27/v17-audio-build/arch/arm/boot/Image"
dtb="$repo/boot/green1/armbian-v17-audio/green1.dtb"
prefix="$here/red1nc-v17-ram-stage"

test "$(sha256sum "$zimage" | cut -d ' ' -f 1)" = ffe0649c302ffe90bb8304d7ee8bb90fb6860c2e493427ae00b8cf0f1b0cb4f9
test "$(sha256sum "$dtb" | cut -d ' ' -f 1)" = eb0463a184fe5d2068d325e0c7531a4d042799a9505aee2cfa2e04248108a2d4
rm -f "$prefix.bin" "$prefix.elf" "$prefix.json"
python3 "$archive/artifacts/maskrom-stage2-generic-agent/build.py" "$zimage" "$image" "$dtb" "$prefix" --factory-dclk
