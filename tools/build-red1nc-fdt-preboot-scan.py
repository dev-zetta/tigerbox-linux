#!/usr/bin/env python3
"""Build a Red1NC RAM scanner with a safe Fastboot fallback property."""

from pathlib import Path
import hashlib
import struct
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
RESOURCE = ROOT / "boot/red1nc/armbian-v17/red1nc-armbian-v17.resource-4m.img"
SOURCE = ROOT / "tools/red1nc-fdt-preboot-scan.S"
OUTPUT = ROOT / "tmp/red1nc/red1nc-fdt-preboot-scan-stage.bin"
RESOURCE_SHA256 = "3029cbad67136250d14affac15cc761b156e81337ed27e65664edf3aca133645"


def be32(value: int) -> bytes:
    return struct.pack(">I", value)


def pad(data: bytes) -> bytes:
    return data + bytes((-len(data)) % 4)


def main() -> None:
    image = RESOURCE.read_bytes()
    assert len(image) == 4 * 1024 * 1024
    assert hashlib.sha256(image).hexdigest() == RESOURCE_SHA256
    entry = image[512:1024]
    assert entry.startswith(b"ENTRrk-kernel.dtb\0")
    sector, size = struct.unpack_from("<II", entry, 260)
    assert sector == 5 and size == 82789
    control = image[sector * 512:sector * 512 + size]
    assert control[:4] == b"\xd0\x0d\xfe\xed"
    assert control[0xdc:0xe0] == b"\xf0\x41\x2d\xe9"
    assert int.from_bytes(control[4:8], "big") == size
    size_word = int.from_bytes(control[4:8], "little")
    command = b"fastboot\0" + bytes(14)
    assert len(command) == 23
    root = be32(1) + pad(b"\0")
    chosen = be32(1) + pad(b"chosen\0")
    prop = be32(3) + be32(len(command)) + be32(0) + pad(command)
    structure = root + chosen + prop + be32(2) + be32(2) + be32(9)
    strings = b"tigerbox,preboot\0"
    strings_offset = 56 + len(structure)
    header = b"".join(map(be32, (0xD00DFEED, strings_offset + len(strings), 56, strings_offset, 40, 17, 16, 0, len(strings), len(structure))))
    fdt = header + bytes(16) + structure + strings
    assert fdt[0x58:0x58 + len(command)] == command
    with tempfile.TemporaryDirectory(prefix="red1nc-fdt-preboot-") as temp:
        obj = Path(temp) / "scan.o"
        binary = Path(temp) / "scan.bin"
        subprocess.run(["arm-none-eabi-as", "-mcpu=cortex-a7", f"--defsym=EXPECTED_SIZE_WORD=0x{size_word:x}", "-o", str(obj), str(SOURCE)], check=True)
        subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", str(obj), str(binary)], check=True)
        code = binary.read_bytes()
    assert len(code) <= 4096
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(code + bytes(4096 - len(code)) + fdt)
    assert OUTPUT.read_bytes()[0x1058:0x1058 + len(command)] == command
    print(f"control FDT {size} bytes; scanner {len(code)} bytes; stage SHA-256 {hashlib.sha256(OUTPUT.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
