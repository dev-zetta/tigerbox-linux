#!/usr/bin/env python3
"""Build Black1's RAM-only U-Boot FDT-address scanner with a Fastboot fallback."""

from pathlib import Path
import struct
import subprocess


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
CONTROL = (HERE / "black1-cold-diagnostic.control.dtb").read_bytes()
STAGE = (HERE / "black1-cold-diagnostic.stage.bin").read_bytes()
BASE = 0x65BF0000
FDT_OFFSET = 0x1000
PROP_DATA_OFFSET = 0x58
COMMAND = b"setenv st;fdt addr 0x64000000;fdt get addr st /chosen tigerbox,stage;go ${st};fastboot\0"


def be32(value: int) -> bytes:
    return struct.pack(">I", value)


def padded(data: bytes) -> bytes:
    return data + bytes((-len(data)) % 4)


assert CONTROL[:4] == bytes.fromhex("d00dfeed")
assert int.from_bytes(CONTROL[4:8], "big") == len(CONTROL)
assert CONTROL[0xDC:0xE0] == STAGE[:4]
assert COMMAND[21:29] == b"64000000"
root = be32(1) + padded(b"\0")
chosen = be32(1) + padded(b"chosen\0")
prop = be32(3) + be32(len(COMMAND)) + be32(0) + padded(COMMAND)
structure = root + chosen + prop + be32(2) + be32(2) + be32(9)
strings = b"tigerbox,preboot\0"
structure_offset = 56
strings_offset = structure_offset + len(structure)
header = b"".join(map(be32, (
    0xD00DFEED, strings_offset + len(strings), structure_offset,
    strings_offset, 40, 17, 16, 0, len(strings), len(structure),
)))
fdt = header + bytes(16) + structure + strings
assert fdt[PROP_DATA_OFFSET:PROP_DATA_OFFSET + len(COMMAND)] == COMMAND

output = HERE / "black1-control-fdt-preboot-probe-stage.bin"
if output.exists():
    raise FileExistsError(output)
object_file = HERE / "black1-control-fdt-preboot-probe.o"
binary_file = HERE / "black1-control-fdt-preboot-probe.bin"
size_word = int.from_bytes(len(CONTROL).to_bytes(4, "big"), "little")
subprocess.run([
    "arm-none-eabi-as", "-mcpu=cortex-a7", f"--defsym=EXPECTED_SIZE_WORD=0x{size_word:x}",
    "-o", str(object_file), str(HERE / "black1-fdt-preboot-probe.S"),
], check=True)
subprocess.run([
    "arm-none-eabi-objcopy", "-O", "binary", str(object_file), str(binary_file),
], check=True)
code = binary_file.read_bytes()
assert len(code) < FDT_OFFSET
output.write_bytes(code + bytes(FDT_OFFSET - len(code)) + fdt)
assert output.read_bytes()[FDT_OFFSET + PROP_DATA_OFFSET:FDT_OFFSET + PROP_DATA_OFFSET + len(COMMAND)] == COMMAND
print(f"Black1 control FDT size={len(CONTROL)} stage={output} code={len(code)} bytes fallback=fastboot")
