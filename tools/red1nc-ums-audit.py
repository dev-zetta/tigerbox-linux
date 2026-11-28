#!/usr/bin/env python3
"""Read-only identity and ext4 header gate for Red1NC U-Boot UMS."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

RAW_SECTORS = 15_269_888
BOOT_BIAS_SECTORS = 8192
UBOOT_SHA256 = "1f224a6a88b81da472e835244ddf91c0f5089d82568fa144b1c1a41aee315483"
RESOURCE_SHA256 = "3029cbad67136250d14affac15cc761b156e81337ed27e65664edf3aca133645"
ROOT_UUID = "f62d9d2cb89346f9aa32e88eb95437ee"


def read_at(fd, offset, length):
    data = os.pread(fd, length, offset)
    if len(data) != length:
        raise RuntimeError(f"Short USB mass-storage read at byte {offset}")
    return data


def no_host_mounts(device):
    result = subprocess.run(["lsblk", "-J", "-o", "NAME,MOUNTPOINTS", str(device)], capture_output=True, text=True, check=True)
    nodes = list(json.loads(result.stdout)["blockdevices"])
    while nodes:
        node = nodes.pop()
        if any(node.get("mountpoints") or []):
            raise RuntimeError(f"Host mounted {node['name']}; stop before raw inspection")
        nodes.extend(node.get("children") or [])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("device", type=Path, help="new USB mass-storage whole-disk node, for example /dev/sdX")
    parser.add_argument("--usb-port", default="1-1", help="observed direct PC USB sysfs port")
    args = parser.parse_args()
    device = args.device.resolve()
    if not stat.S_ISBLK(device.stat().st_mode) or not device.name.startswith("sd"):
        raise RuntimeError("Expected a whole SCSI USB block device")
    sysfs = (Path("/sys/class/block") / device.name / "device").resolve()
    if f"/{args.usb_port}/" not in str(sysfs) and f"/{args.usb_port}:" not in str(sysfs):
        raise RuntimeError(f"Block device is not on USB port {args.usb_port}: {sysfs}")
    sectors = int((Path("/sys/class/block") / device.name / "size").read_text())
    if sectors not in (RAW_SECTORS, RAW_SECTORS - BOOT_BIAS_SECTORS):
        raise RuntimeError(f"Unexpected exposed eMMC capacity: {sectors} sectors")
    no_host_mounts(device)
    fd = os.open(device, os.O_RDONLY | os.O_CLOEXEC)
    try:
        candidates = [("raw", 0), ("logical-plus-8192", BOOT_BIAS_SECTORS * 512)]
        matched = []
        for label, bias in candidates:
            uboot_offset = 8 * 1024 * 1024 - bias
            resource_offset = 12 * 1024 * 1024 - bias
            if min(uboot_offset, resource_offset) < 0:
                continue
            uboot = hashlib.sha256(read_at(fd, uboot_offset, 4 * 1024 * 1024)).hexdigest()
            resource = hashlib.sha256(read_at(fd, resource_offset, 4 * 1024 * 1024)).hexdigest()
            if uboot == UBOOT_SHA256 and resource == RESOURCE_SHA256:
                matched.append((label, bias))
        if len(matched) != 1:
            raise RuntimeError("Neither unique LBA mapping matched Red1NC's signed U-Boot and Linux resource")
        label, bias = matched[0]
        superblock = read_at(fd, 16 * 1024 * 1024 - bias + 1024, 1024)
        if superblock[56:58] != b"\x53\xef" or superblock[104:120].hex() != ROOT_UUID:
            raise RuntimeError("Red1NC root ext4 magic or UUID does not match")
        print(json.dumps({
            "device": str(device), "usb_sysfs": str(sysfs), "sectors": sectors,
            "lba_mapping": label, "raw_to_exposed_bias_bytes": bias,
            "signed_uboot_sha256": UBOOT_SHA256, "resource_sha256": RESOURCE_SHA256,
            "root_ext4_uuid": ROOT_UUID, "root_header": "valid", "host_mounts": "none",
            "mode": "read-only",
        }, indent=2))
    finally:
        os.close(fd)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
