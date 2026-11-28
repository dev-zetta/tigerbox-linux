#!/usr/bin/env python3
"""Build a RAM scanner whose saved command falls back to signed U-Boot Fastboot."""

from pathlib import Path
import struct
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
RESOURCE = HERE / "red1nc-armbian-v17.resource-4m.img"
SOURCE = REPO / "boot/green1/control-fdt-preboot-probe.S"
STAGE = HERE / "red1nc-preboot-scanner-stage.bin"
FDT_OFFSET = 0x1000
COMMAND = b"setenv st;fdt addr 0xFFFFFFFF;fdt get addr st /chosen tigerbox,stage;go ${st};fastboot\0"


def be32(value):
    return struct.pack(">I", value)


def pad(data):
    return data + bytes((-len(data)) % 4)


resource = RESOURCE.read_bytes()
entry = resource[512:1024]
offset, expected_size = struct.unpack_from("<II", entry, 260)
control = resource[offset * 512:offset * 512 + expected_size]
assert entry.startswith(b"ENTRrk-kernel.dtb\0")
assert len(control) == expected_size == 82789
assert control[:4] == b"\xd0\x0d\xfe\xed"
assert control[0xdc:0xe0] == b"\xf0\x41\x2d\xe9"
assert COMMAND[21:29] == b"FFFFFFFF"

root = be32(1) + pad(b"\0")
chosen = be32(1) + pad(b"chosen\0")
prop = be32(3) + be32(len(COMMAND)) + be32(0) + pad(COMMAND)
structure = root + chosen + prop + be32(2) + be32(2) + be32(9)
strings = b"tigerbox,preboot\0"
struct_offset = 56
strings_offset = struct_offset + len(structure)
header = b"".join(map(be32, (0xD00DFEED, strings_offset + len(strings), struct_offset, strings_offset, 40, 17, 16, 0, len(strings), len(structure))))
fdt = header + bytes(16) + structure + strings
assert fdt[0x58:0x58 + len(COMMAND)] == COMMAND

size_word = int.from_bytes(expected_size.to_bytes(4, "big"), "little")
with tempfile.TemporaryDirectory(prefix="red1nc-preboot-") as work:
    obj = Path(work) / "scanner.o"
    raw = Path(work) / "scanner.bin"
    subprocess.run(["arm-none-eabi-as", "-mcpu=cortex-a7", f"--defsym=EXPECTED_SIZE_WORD=0x{size_word:x}", "-o", str(obj), str(SOURCE)], check=True)
    subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", str(obj), str(raw)], check=True)
    code = raw.read_bytes()

assert len(code) < FDT_OFFSET
STAGE.write_bytes(code + bytes(FDT_OFFSET - len(code)) + fdt)
print(f"control FDT={expected_size} bytes; scanner={len(code)} bytes; stage={STAGE.stat().st_size} bytes")
