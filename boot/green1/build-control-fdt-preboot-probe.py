#!/usr/bin/env python3
"""Build a RAM-only FDT scanner that prepares a guarded U-Boot preboot string."""

from pathlib import Path
import struct
import subprocess

HERE = Path(__file__).resolve().parent
BASE = 0x65BF0000
FDT_OFFSET = 0x1000
PROP_DATA_OFFSET = 0x58
EXPECTED_SIZE = len((HERE / "green1-resource-stub.dtb").read_bytes())
COMMAND = b"setenv st;fdt addr 0xFFFFFFFF;fdt get addr st /chosen tigerbox,stage;go ${st}\0"


def be32(value: int) -> bytes:
    return struct.pack(">I", value)


def pad(data: bytes) -> bytes:
    return data + bytes((-len(data)) % 4)


root = be32(1) + pad(b"\0")
chosen = be32(1) + pad(b"chosen\0")
prop = be32(3) + be32(len(COMMAND)) + be32(0) + pad(COMMAND)
structure = root + chosen + prop + be32(2) + be32(2) + be32(9)
strings = b"tigerbox,preboot\0"
struct_off = 56
strings_off = struct_off + len(structure)
header = b"".join(map(be32, (0xD00DFEED, strings_off + len(strings), struct_off, strings_off, 40, 17, 16, 0, len(strings), len(structure))))
fdt = header + bytes(16) + structure + strings
assert fdt[PROP_DATA_OFFSET:PROP_DATA_OFFSET + len(COMMAND)] == COMMAND
assert COMMAND[21:29] == b"FFFFFFFF"

source = HERE / "control-fdt-preboot-probe.S"
obj = HERE / "control-fdt-preboot-probe.o"
raw = HERE / "control-fdt-preboot-probe.bin"
stage = HERE / "control-fdt-preboot-probe-stage.bin"
size_word = int.from_bytes(EXPECTED_SIZE.to_bytes(4, "big"), "little")
subprocess.run(["arm-none-eabi-as", "-mcpu=cortex-a7", f"--defsym=EXPECTED_SIZE_WORD=0x{size_word:x}", "-o", str(obj), str(source)], check=True)
subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", str(obj), str(raw)], check=True)
code = raw.read_bytes()
assert len(code) < FDT_OFFSET
stage.write_bytes(code + bytes(FDT_OFFSET - len(code)) + fdt)
assert stage.read_bytes()[FDT_OFFSET + PROP_DATA_OFFSET:FDT_OFFSET + PROP_DATA_OFFSET + len(COMMAND)] == COMMAND
print(f"FDT size={EXPECTED_SIZE} stage={stage} code={len(code)} bytes preboot={COMMAND.decode()!r}")
