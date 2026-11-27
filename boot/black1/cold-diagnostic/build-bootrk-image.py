#!/usr/bin/env python3
"""Pack Black1's tested Linux kernel into its factory Android boot format."""

import argparse
import hashlib
from pathlib import Path
import struct


STOCK_HEADER_SHA256 = "9028fa5c84dd1acf921ecaf7287cceeb0506817fdf7810dcaff4488fbb2076a6"
PAGE = 0x4000
SECOND_SIZE = 0x12E000


def rounded(size: int) -> int:
    return (size + PAGE - 1) // PAGE * PAGE


def empty_newc() -> bytes:
    name = b"TRAILER!!!\0"
    fields = (0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, len(name), 0)
    header = b"070701" + b"".join(f"{field:08x}".encode() for field in fields)
    result = header + name
    return result.ljust((len(result) + 3) // 4 * 4, b"\0")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock_header_page", type=Path)
    parser.add_argument("zimage", type=Path)
    parser.add_argument("linux_dtb", type=Path)
    parser.add_argument("factory_resource", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--empty-ramdisk", action="store_true",
                        help="add a valid empty cpio ramdisk for bootloaders requiring one")
    args = parser.parse_args()

    header = bytearray(args.stock_header_page.read_bytes())
    assert len(header) == PAGE and header[:8] == b"ANDROID!"
    assert hashlib.sha256(header).hexdigest() == STOCK_HEADER_SHA256
    stock = struct.unpack_from("<10I", header, 8)
    assert stock == (0x6BD648, 0x60408000, 0x181FA4, 0x62000000,
                     SECOND_SIZE, 0x60F00000, 0x60088000, PAGE, 0, 0)

    kernel = args.zimage.read_bytes()
    ramdisk = empty_newc() if args.empty_ramdisk else b""
    dtb = args.linux_dtb.read_bytes()
    resource = bytearray(args.factory_resource.read_bytes()[:SECOND_SIZE])
    assert kernel[0x24:0x28] == b"\x18\x28\x6f\x01"
    assert dtb[:4] == b"\xd0\x0d\xfe\xed"
    assert len(resource) == SECOND_SIZE and resource[:4] == b"RSCE"
    dtb_entry = resource[512:1024]
    assert dtb_entry[:4] == b"ENTR" and dtb_entry[4:260].split(b"\0")[0] == b"rk-kernel.dtb"
    start, old_size = struct.unpack_from("<II", dtb_entry, 260)
    assert start == 3 and old_size > len(dtb)
    resource[start * 512:start * 512 + old_size] = bytes(old_size)
    resource[start * 512:start * 512 + len(dtb)] = dtb
    struct.pack_into("<I", resource, 512 + 264, len(dtb))

    # The stock loader's addresses and 16 KiB page geometry are retained.
    # The Linux kernel has a built-in initramfs. The optional external cpio
    # contains only TRAILER!!! and cannot replace its /init. The second image
    # is a factory-shaped resource with the Linux DTB.
    struct.pack_into("<I", header, 8, len(kernel))
    struct.pack_into("<I", header, 16, len(ramdisk))
    struct.pack_into("<I", header, 24, len(resource))
    command_line = (
        b"console=tty0 console=ttyS2,115200n8 rdinit=/init maxcpus=1 "
        b"clk_ignore_unused consoleblank=0 cma=8M fbcon=rotate:1 "
        b"blkdevparts=mmcblk0:16M@0(boot),0x1d0800000@16M(armbian),"
        b"8M@0x1d1800000(linuxboot) tigerbox.rootmode=persistent"
    )
    assert len(command_line) < 512
    header[64:576] = command_line.ljust(512, b"\0")
    image_id = hashlib.sha1()
    for payload in (kernel, ramdisk, bytes(resource)):
        image_id.update(payload)
        image_id.update(struct.pack("<I", len(payload)))
    image_id.update(struct.pack("<I", 0))
    header[576:608] = image_id.digest().ljust(32, b"\0")

    image = (bytes(header) + kernel.ljust(rounded(len(kernel)), b"\0")
             + ramdisk.ljust(rounded(len(ramdisk)), b"\0")
             + resource.ljust(rounded(len(resource)), b"\0"))
    assert len(image) < 8 * 1024 * 1024
    assert image[:8] == b"ANDROID!"
    assert image[PAGE:PAGE + len(kernel)] == kernel
    second_offset = PAGE + rounded(len(kernel)) + rounded(len(ramdisk))
    assert image[second_offset:second_offset + 4] == b"RSCE"
    args.output.write_bytes(image)
    print(f"{args.output}: {len(image)} bytes, SHA-256 {hashlib.sha256(image).hexdigest()}")


if __name__ == "__main__":
    main()
