#!/usr/bin/env python3
"""Build a Black1-only signed-U-Boot diagnostic from its verified stock backup."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SECTOR = 512
RESOURCE_LBA = 32768
RESOURCE_SECTORS = 8192
TAIL_LBA = 15253504
TAIL_SECTORS = 16384
UBOOT_BIAS = 8192
BLACK1_BACKUP_SHA256 = "6ca059cdc605d5c07c06c11e5f6e801143fb1ce821c96ac080038ddb274e5dba"
BLACK1_UBOOT_SHA256 = "1f224a6a88b81da472e835244ddf91c0f5089d82568fa144b1c1a41aee315483"
BLACK1_DTB_SHA256 = "3b5dd6e8d3eafface10cf8dedf8acad6d6406b8c1a8541e1c6849b47d10317d5"
LOGO_SHA256 = "8530caf785019d5723427bb10a28c9bb0d6c0f4c903385aa771ba197850b2a91"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sectors(size: int) -> int:
    return (size + SECTOR - 1) // SECTOR


def align(size: int, step: int = 4) -> int:
    return (size + step - 1) // step * step


def chosen_property(dtb: bytes, name: bytes, value: bytes) -> bytes:
    header = list(struct.unpack_from(">10I", dtb))
    assert header[0] == 0xD00DFEED and header[1] == len(dtb)
    structure, strings = header[2:4]
    names: list[bytes] = []
    pos = structure
    insert_at = None
    while pos < structure + header[9]:
        token_at = pos
        token = struct.unpack_from(">I", dtb, pos)[0]
        pos += 4
        if token == 1:
            end = dtb.index(0, pos)
            names.append(dtb[pos:end])
            pos = align(end + 1)
        elif token == 2:
            if names == [b"", b"chosen"]:
                insert_at = token_at
                break
            names.pop()
        elif token == 3:
            length = struct.unpack_from(">I", dtb, pos)[0]
            pos += 8 + align(length)
        elif token == 4:
            continue
        elif token == 9:
            break
        else:
            raise ValueError(f"Unknown FDT token {token} at {token_at:x}")
    if insert_at is None:
        raise ValueError("Factory DTB has no /chosen node")
    prop = struct.pack(">III", 3, len(value), header[8]) + value
    prop += bytes(align(len(prop)) - len(prop))
    strings_end = strings + header[8]
    result = dtb[:insert_at] + prop + dtb[insert_at:strings_end] + name + b"\0" + dtb[strings_end:]
    header[1] = len(result)
    header[3] += len(prop)
    header[8] += len(name) + 1
    header[9] += len(prop)
    return struct.pack(">10I", *header) + result[40:]


def resource_entry(name: bytes, start: int, size: int) -> bytes:
    assert len(name) < 256
    return (b"ENTR" + name.ljust(256, b"\0") + struct.pack("<II", start, size)).ljust(SECTOR, b"\0")


def make_resource(control: bytes, logo: bytes) -> bytes:
    image = bytearray(RESOURCE_SECTORS * SECTOR)
    image[:16] = b"RSCE" + struct.pack("<HHBBBxI", 0, 0, 1, 1, 1, 2)
    dtb_start = 3
    logo_start = dtb_start + sectors(len(control))
    assert logo_start + sectors(len(logo)) <= RESOURCE_SECTORS
    image[SECTOR:2 * SECTOR] = resource_entry(b"rk-kernel.dtb", dtb_start, len(control))
    image[2 * SECTOR:3 * SECTOR] = resource_entry(b"logo.bmp", logo_start, len(logo))
    image[dtb_start * SECTOR:dtb_start * SECTOR + len(control)] = control
    image[logo_start * SECTOR:logo_start * SECTOR + len(logo)] = logo
    return bytes(image)


def make_uimage(kernel: bytes) -> bytes:
    fields = (0x27051956, 0, 0, len(kernel), 0x62000000, 0x62000000,
              zlib.crc32(kernel), 5, 2, 2, 0, b"Black1 Linux 6.6 diagnostic".ljust(32, b"\0"))
    header = struct.pack(">7I4B32s", *fields)
    fields = (fields[0], zlib.crc32(header), *fields[2:])
    return struct.pack(">7I4B32s", *fields) + kernel


def make_stage(kernel_lba: int, kernel_sectors: int, dtb_lba: int, dtb_sectors: int) -> bytes:
    with tempfile.TemporaryDirectory(prefix="black1-cold-stage-") as temp:
        obj = Path(temp) / "stage.o"
        raw = Path(temp) / "stage.bin"
        subprocess.run([
            "arm-none-eabi-as", "-mcpu=cortex-a7",
            f"--defsym=KERNEL_LBA={kernel_lba - UBOOT_BIAS}",
            f"--defsym=KERNEL_SECTORS={kernel_sectors}",
            f"--defsym=DTB_LBA={dtb_lba - UBOOT_BIAS}",
            f"--defsym=DTB_SECTORS={dtb_sectors}",
            "--defsym=DTB_LOAD_ADDRESS=0x64800000",
            "-o", str(obj), str(REPO / "boot/green1/uboot-resource-boot-stub.S"),
        ], check=True)
        subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", str(obj), str(raw)], check=True)
        return raw.read_bytes()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock_first32m", type=Path)
    parser.add_argument("zimage", type=Path)
    parser.add_argument("linux_dtb", type=Path)
    parser.add_argument("output_prefix", type=Path)
    args = parser.parse_args()

    backup = args.stock_first32m.read_bytes()
    assert len(backup) == 32 * 1024 * 1024 and sha256(backup) == BLACK1_BACKUP_SHA256
    uboot = backup[16384 * SECTOR:24576 * SECTOR]
    assert sha256(uboot) == BLACK1_UBOOT_SHA256
    original_resource = backup[RESOURCE_LBA * SECTOR:(RESOURCE_LBA + RESOURCE_SECTORS) * SECTOR]
    assert original_resource[:4] == b"RSCE"
    original_entries = []
    for index, expected_name in enumerate((b"rk-kernel.dtb", b"logo.bmp"), 1):
        entry = original_resource[index * SECTOR:(index + 1) * SECTOR]
        assert entry[:4] == b"ENTR" and entry[4:260].split(b"\0")[0] == expected_name
        offset, size = struct.unpack_from("<II", entry, 260)
        original_entries.append(original_resource[offset * SECTOR:offset * SECTOR + size])
    factory_dtb, logo = original_entries
    assert sha256(factory_dtb) == BLACK1_DTB_SHA256 and sha256(logo) == LOGO_SHA256
    kernel = args.zimage.read_bytes()
    linux_dtb = args.linux_dtb.read_bytes()
    assert kernel[0x24:0x28] == b"\x18\x28\x6f\x01"
    assert linux_dtb[:4] == b"\xd0\x0d\xfe\xed"
    uimage = make_uimage(kernel)
    assert len(uimage) < 0x800000
    kernel_sectors, dtb_sectors = sectors(len(uimage)), sectors(len(linux_dtb))
    assert kernel_sectors + dtb_sectors <= TAIL_SECTORS
    dtb_lba = TAIL_LBA + kernel_sectors
    stage = make_stage(TAIL_LBA, kernel_sectors, dtb_lba, dtb_sectors)
    assert len(stage) == 276
    control = chosen_property(factory_dtb, b"tigerbox,stage", stage)
    resource = make_resource(control, logo)
    assert resource[:16] == original_resource[:16]
    assert sha256(logo) == LOGO_SHA256
    tail = bytearray(TAIL_SECTORS * SECTOR)
    tail[:len(uimage)] = uimage
    dtb_offset = kernel_sectors * SECTOR
    tail[dtb_offset:dtb_offset + len(linux_dtb)] = linux_dtb

    prefix = args.output_prefix
    prefix.parent.mkdir(parents=True, exist_ok=True)
    files = {
        "resource": prefix.with_suffix(".resource-4m.img"),
        "tail": prefix.with_suffix(".tail-8m.img"),
        "control_dtb": prefix.with_suffix(".control.dtb"),
        "uimage": prefix.with_suffix(".uImage"),
        "stage": prefix.with_suffix(".stage.bin"),
        "manifest": prefix.with_suffix(".json"),
    }
    for key, content in (("resource", resource), ("tail", tail), ("control_dtb", control),
                         ("uimage", uimage), ("stage", stage)):
        if files[key].exists():
            raise FileExistsError(files[key])
        files[key].write_bytes(content)
    manifest = {
        "target_emmc_cid": "15010038475446345206c14ff47e97e3",
        "signed_uboot_sha256": sha256(uboot),
        "original_resource_sha256": sha256(original_resource),
        "resource_physical_lba": RESOURCE_LBA,
        "resource_sectors": RESOURCE_SECTORS,
        "resource_sha256": sha256(resource),
        "factory_control_dtb_sha256": sha256(factory_dtb),
        "control_dtb_sha256": sha256(control),
        "factory_logo_sha256": sha256(logo),
        "tail_physical_lba": TAIL_LBA,
        "tail_sectors": TAIL_SECTORS,
        "tail_sha256": sha256(tail),
        "kernel_physical_lba": TAIL_LBA,
        "kernel_sectors": kernel_sectors,
        "kernel_zimage_sha256": sha256(kernel),
        "kernel_uimage_sha256": sha256(uimage),
        "dtb_physical_lba": dtb_lba,
        "dtb_sectors": dtb_sectors,
        "linux_dtb_sha256": sha256(linux_dtb),
        "stage_sha256": sha256(stage),
    }
    files["manifest"].write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
