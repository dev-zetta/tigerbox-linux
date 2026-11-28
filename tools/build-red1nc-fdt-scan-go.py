#!/usr/bin/env python3
"""Build a bounded RAM scanner for Red1NC's installed U-Boot control FDT."""

from pathlib import Path
import hashlib
import struct
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
RESOURCE = ROOT / "boot/red1nc/armbian-v17/red1nc-armbian-v17.resource-4m.img"
SOURCE = ROOT / "tools/red1nc-fdt-scan-go.S"
OUTPUT = ROOT / "tmp/red1nc/red1nc-fdt-scan-go-4k.bin"
RESOURCE_SHA256 = "3029cbad67136250d14affac15cc761b156e81337ed27e65664edf3aca133645"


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
    with tempfile.TemporaryDirectory(prefix="red1nc-fdt-scan-") as temp:
        obj = Path(temp) / "scan.o"
        binary = Path(temp) / "scan.bin"
        subprocess.run(["arm-none-eabi-as", "-mcpu=cortex-a7", f"--defsym=EXPECTED_SIZE_WORD=0x{size_word:x}", "-o", str(obj), str(SOURCE)], check=True)
        subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", str(obj), str(binary)], check=True)
        code = binary.read_bytes()
    assert len(code) <= 4096
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(code + bytes(4096 - len(code)))
    print(f"control FDT {size} bytes; scanner {len(code)} bytes; RAM stage SHA-256 {hashlib.sha256(OUTPUT.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
