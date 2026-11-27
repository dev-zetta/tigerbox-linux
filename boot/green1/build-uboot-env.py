#!/usr/bin/env python3
"""Build one RK3128 U-Boot environment sector using its observed CRC table."""

import argparse
from pathlib import Path
import struct


def rk_crc32(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte << 24
        for _ in range(8):
            crc = ((crc << 1) ^ (0x04C10DB7 if crc & 0x80000000 else 0)) & 0xFFFFFFFF
    return crc


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--bootcmd", required=True)
    parser.add_argument("--fastboot-unlocked", choices=("0", "1"))
    parser.add_argument("--preboot")
    args = parser.parse_args()
    source = args.source.read_bytes()
    if len(source) != 512:
        parser.error("source must be one 512-byte sector")
    entries = [entry for entry in source[4:].split(b"\0") if entry]
    original = [entry for entry in entries if entry.startswith(b"bootcmd=")]
    if len(original) != 1:
        parser.error("source must have exactly one bootcmd entry")
    replacement = b"bootcmd=" + args.bootcmd.encode("ascii")
    entries[entries.index(original[0])] = replacement
    if args.fastboot_unlocked is not None:
        unlock_entries = [entry for entry in entries if entry.startswith(b"fastboot_unlocked=")]
        if len(unlock_entries) != 1:
            parser.error("source must have exactly one fastboot_unlocked entry")
        entries[entries.index(unlock_entries[0])] = b"fastboot_unlocked=" + args.fastboot_unlocked.encode("ascii")
    if args.preboot is not None:
        entries = [entry for entry in entries if not entry.startswith(b"preboot=")]
        entries.append(b"preboot=" + args.preboot.encode("ascii"))
    data = b"\0".join(entries) + b"\0\0"
    if len(data) > 508:
        parser.error("environment exceeds 508 data bytes")
    data = data.ljust(508, b"\0")
    result = struct.pack("<I", rk_crc32(data)) + data
    if args.output.exists():
        parser.error("refusing to overwrite output")
    args.output.write_bytes(result)
    print(f"Rockchip CRC={rk_crc32(data):08x} bootcmd={args.bootcmd} fastboot_unlocked={args.fastboot_unlocked} preboot={args.preboot}")


if __name__ == "__main__":
    main()
