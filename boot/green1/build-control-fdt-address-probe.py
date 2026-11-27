#!/usr/bin/env python3
"""Build a RAM-only U-Boot helper and tiny DTB that reports a factory DTB address."""

from pathlib import Path
import argparse
import struct
import subprocess

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--size", type=int, default=82486, help="Expected FDT total size in bytes")
parser.add_argument("--suffix", default="", help="Artifact suffix")
parser.add_argument("--source", default="control-fdt-address-probe.S", help="ARM assembly source in this directory")
parser.add_argument("--lba", type=int, default=64, help="eMMC LBA for the storage-read helper")
args = parser.parse_args()
BASE = 0x65BF0000
FDT_OFFSET = 0x1000
PROPERTY_DATA_OFFSET = 0x58


def be32(value: int) -> bytes:
    return struct.pack(">I", value)


def padded(data: bytes) -> bytes:
    return data + bytes((-len(data)) % 4)


root = be32(1) + padded(b"\0")
chosen = be32(1) + padded(b"chosen\0")
value = b"FFFFFFFF\0"
prop = be32(3) + be32(len(value)) + be32(0) + padded(value)
structure = root + chosen + prop + be32(2) + be32(2) + be32(9)
strings = b"tigerbox,address\0"
header_len = 40
reserve = bytes(16)
struct_off = header_len + len(reserve)
strings_off = struct_off + len(structure)
fdt = b"".join(
    map(
        be32,
        (
            0xD00DFEED,
            strings_off + len(strings),
            struct_off,
            strings_off,
            header_len,
            17,
            16,
            0,
            len(strings),
            len(structure),
        ),
    )
) + reserve + structure + strings
assert fdt[PROPERTY_DATA_OFFSET : PROPERTY_DATA_OFFSET + 8] == b"FFFFFFFF"
assert fdt[:4] == bytes.fromhex("d00dfeed")

source = HERE / args.source
stem = "control-fdt-address-probe" + args.suffix
obj = HERE / f"{stem}.o"
binary = HERE / f"{stem}.bin"
size_word = int.from_bytes(args.size.to_bytes(4, "big"), "little")
subprocess.run(["arm-none-eabi-as", "-mcpu=cortex-a7", f"--defsym=EXPECTED_SIZE_WORD=0x{size_word:x}", f"--defsym=READ_LBA={args.lba}", "-o", str(obj), str(source)], check=True)
subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", str(obj), str(binary)], check=True)
code = binary.read_bytes()
assert len(code) < FDT_OFFSET
stage = code + bytes(FDT_OFFSET - len(code)) + fdt
path = HERE / f"{stem}-stage.bin"
path.write_bytes(stage)
print(f"stage={path} size={len(stage)} code={len(code)} fdt=0x{BASE + FDT_OFFSET:x}")
