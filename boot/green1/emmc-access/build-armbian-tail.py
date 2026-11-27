#!/usr/bin/env python3
"""Package Green1's Armbian kernel in a reserved eMMC tail and retarget its U-Boot stage."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib


HERE = Path(__file__).resolve().parent
SECTOR = 512
TAIL_PHYSICAL_LBA = 15253504
TAIL_SECTORS = 16384
UBOOT_LBA_BIAS = 8192
RESOURCE_SHA256 = "1a640782c0c99ae74533819b9ddbf717d87797a7def7ec87e7af7a775bb70fec"
BOOTARGS_TAIL = b"8M@0x1d1800000(linuxboot)"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sectors(length: int) -> int:
    return (length + SECTOR - 1) // SECTOR


def uimage(payload: bytes, name: bytes) -> bytes:
    assert len(name) <= 32
    fields = (0x27051956, 0, 0, len(payload), 0x62000000, 0x62000000,
              zlib.crc32(payload), 5, 2, 2, 0, name.ljust(32, b"\0"))
    header = struct.pack(">7I4B32s", *fields)
    fields = (fields[0], zlib.crc32(header), *fields[2:])
    return struct.pack(">7I4B32s", *fields) + payload


def assemble(kernel_lba: int, dtb_lba: int, kernel_sectors: int, dtb_sectors: int) -> bytes:
    with tempfile.TemporaryDirectory(prefix="green1-tail-stub-") as temp:
        obj = Path(temp) / "stage.o"
        raw = Path(temp) / "stage.bin"
        subprocess.run([
            "arm-none-eabi-as", "-mcpu=cortex-a7",
            f"--defsym=KERNEL_LBA={kernel_lba}",
            f"--defsym=DTB_LBA={dtb_lba}",
            f"--defsym=KERNEL_SECTORS={kernel_sectors}",
            f"--defsym=DTB_SECTORS={dtb_sectors}",
            "--defsym=DTB_LOAD_ADDRESS=0x64800000",
            "-o", str(obj), str(HERE.parent / "uboot-resource-boot-stub.S"),
        ], check=True)
        subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", str(obj), str(raw)], check=True)
        return raw.read_bytes()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zimage", type=Path)
    parser.add_argument("dtb", type=Path)
    parser.add_argument("output_prefix", type=Path)
    parser.add_argument("--target-cid", default="15010038475446345206f710fe168895")
    parser.add_argument("--label", default="Green1")
    args = parser.parse_args()
    assert len(args.target_cid) == 32 and all(c in "0123456789abcdef" for c in args.target_cid)
    assert args.label.isascii() and len(args.label) <= 14

    current_resource = (HERE / "green1-resource-stub-4m.img").read_bytes()
    old_stub = (HERE / "uboot-resource-boot-stub.bin").read_bytes()
    assert len(current_resource) == 8192 * SECTOR and sha256(current_resource) == RESOURCE_SHA256
    assert current_resource.count(old_stub) == 1
    old_uimage = (HERE / "green1-linux-6.6.89.uImage").read_bytes()
    assert uimage(old_uimage[64:], b"Green1 Linux eMMC clean") == old_uimage

    kernel = args.zimage.read_bytes()
    dtb = args.dtb.read_bytes()
    assert kernel[0x24:0x28] == b"\x18\x28\x6f\x01", "Expected an ARM zImage"
    assert dtb[:4] == b"\xd0\x0d\xfe\xed" and BOOTARGS_TAIL in dtb
    wrapped = uimage(kernel, f"{args.label} Armbian 6.6.89".encode("ascii"))
    assert len(wrapped) < 0x800000, "uImage must not overlap the DTB load address"
    kernel_sectors = sectors(len(wrapped))
    dtb_sectors = sectors(len(dtb))
    assert kernel_sectors + dtb_sectors <= TAIL_SECTORS
    dtb_physical_lba = TAIL_PHYSICAL_LBA + kernel_sectors
    stage = assemble(TAIL_PHYSICAL_LBA - UBOOT_LBA_BIAS,
                     dtb_physical_lba - UBOOT_LBA_BIAS,
                     kernel_sectors, dtb_sectors)
    assert len(stage) == len(old_stub)
    resource = current_resource.replace(old_stub, stage)
    assert len(resource) == len(current_resource) and resource.count(stage) == 1
    changed = [i for i, (old, new) in enumerate(zip(current_resource, resource)) if old != new]
    assert changed and changed[0] // SECTOR == changed[-1] // SECTOR
    patch_resource_sector = changed[0] // SECTOR
    patch_sector = resource[patch_resource_sector * SECTOR:(patch_resource_sector + 1) * SECTOR]
    tail = bytearray(TAIL_SECTORS * SECTOR)
    tail[:len(wrapped)] = wrapped
    dtb_offset = kernel_sectors * SECTOR
    tail[dtb_offset:dtb_offset + len(dtb)] = dtb

    prefix = args.output_prefix
    prefix.parent.mkdir(parents=True, exist_ok=True)
    outputs = {
        "resource": prefix.with_suffix(".resource-4m.img"),
        "tail": prefix.with_suffix(".tail-8m.img"),
        "uimage": prefix.with_suffix(".uImage"),
        "stub": prefix.with_suffix(".stub.bin"),
        "patch_sector": prefix.with_suffix(".patch-sector-512.bin"),
        "manifest": prefix.with_suffix(".json"),
    }
    outputs["resource"].write_bytes(resource)
    outputs["tail"].write_bytes(tail)
    outputs["uimage"].write_bytes(wrapped)
    outputs["stub"].write_bytes(stage)
    outputs["patch_sector"].write_bytes(patch_sector)
    manifest = {
        "target_emmc_cid": args.target_cid,
        "current_resource_sha256": RESOURCE_SHA256,
        "resource_physical_lba": 24576,
        "resource_sectors": 8192,
        "new_resource_sha256": sha256(resource),
        "tail_physical_lba": TAIL_PHYSICAL_LBA,
        "tail_sectors": TAIL_SECTORS,
        "tail_sha256": sha256(tail),
        "kernel_physical_lba": TAIL_PHYSICAL_LBA,
        "kernel_uboot_logical_lba": TAIL_PHYSICAL_LBA - UBOOT_LBA_BIAS,
        "kernel_sectors": kernel_sectors,
        "kernel_zimage_sha256": sha256(kernel),
        "kernel_uimage_sha256": sha256(wrapped),
        "dtb_physical_lba": dtb_physical_lba,
        "dtb_uboot_logical_lba": dtb_physical_lba - UBOOT_LBA_BIAS,
        "dtb_sectors": dtb_sectors,
        "dtb_sha256": sha256(dtb),
        "stub_sha256": sha256(stage),
        "patch_physical_lba": 24576 + patch_resource_sector,
        "patch_sector_sha256": sha256(patch_sector),
        "preserved_factory_resource_bytes_outside_stage": True,
    }
    outputs["manifest"].write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
