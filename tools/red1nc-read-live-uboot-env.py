#!/usr/bin/env python3
"""Read Red1NC's 512-byte U-Boot environment from eMMC through RAM Linux."""

import argparse
import hashlib
import importlib.util
from pathlib import Path
import re
import struct

REPO = Path(__file__).resolve().parents[1]
USB_HELPER = REPO / "tools/usb-serial-command.py"
CRC_HELPER = REPO / "boot/green1/build-uboot-env.py"
CID = b"15010038475446345206de9c4852a773"
OUT = REPO / "tmp/red1nc/live-uboot-env-after-fastboot.bin"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=Path, default=Path("/dev/ttyACM1"))
    args = parser.parse_args()
    usb = load(USB_HELPER, "usb_serial_command")
    crc = load(CRC_HELPER, "rk_uboot_crc")
    if OUT.exists():
        raise RuntimeError(f"Refusing to overwrite {OUT}")
    identity = usb.run(args.port, "printf 'CID='; cat /sys/class/block/mmcblk0/device/cid; printf 'SIZE='; cat /sys/block/mmcblk0/size", 20)
    lines = identity.replace(b"\r", b"").splitlines()
    if b"CID=" + CID not in lines or b"SIZE=15269888" not in lines:
        raise RuntimeError("Unexpected Red1NC eMMC identity or size")
    command = "printf 'RED1NC_ENV_HEX_BEGIN\\n'; dd if=/dev/mmcblk0 bs=512 skip=8128 count=1 2>/dev/null | hexdump -v -e '1/1 \"%02x\"'; printf '\\nRED1NC_ENV_HEX_END\\n'"
    response = usb.run(args.port, command, 30).replace(b"\r", b"")
    match = re.search(rb"^RED1NC_ENV_HEX_BEGIN\n([0-9a-f]{1024})\nRED1NC_ENV_HEX_END$", response, re.MULTILINE)
    if not match:
        raise RuntimeError("Did not receive exactly one complete 512-byte environment sector")
    data = bytes.fromhex(match.group(1).decode("ascii"))
    stored = struct.unpack_from("<I", data)[0]
    actual = crc.rk_crc32(data[4:])
    if actual != stored:
        raise RuntimeError(f"Rockchip U-Boot environment CRC mismatch: stored {stored:08x}, computed {actual:08x}")
    entries = [entry for entry in data[4:].split(b"\0") if entry]
    if len(entries) != len(set(entries)) or any(b"=" not in entry for entry in entries):
        raise RuntimeError("U-Boot environment entries are malformed")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.touch(mode=0o600, exist_ok=False)
    OUT.write_bytes(data)
    print(f"Red1NC live U-Boot env: 512 bytes, CRC verified, SHA-256 {hashlib.sha256(data).hexdigest()}")
    for key in (b"bootcmd", b"preboot", b"fastboot_unlocked"):
        values = [entry.partition(b"=")[2] for entry in entries if entry.partition(b"=")[0] == key]
        print(f"{key.decode()}={values[0].decode('ascii', 'replace') if len(values)==1 else '<missing or duplicate>'}")


if __name__ == "__main__":
    main()
