#!/usr/bin/env python3
"""Find Red1NC's loaded control FDT and save a Fastboot-fallback eMMC boot hook."""

import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import sys

REPO = Path(__file__).resolve().parents[1]
FASTBOOT = Path("/home/gmax/platform-tools/fastboot")
SERIAL = "ciRj397QhipnJX4ow8apQd"
RESOURCE = REPO / "boot/red1nc/armbian-v17/red1nc-armbian-v17.resource-4m.img"
RESOURCE_SHA256 = "3029cbad67136250d14affac15cc761b156e81337ed27e65664edf3aca133645"
SCANNER = REPO / "boot/red1nc/armbian-v17/red1nc-preboot-scanner-stage.bin"
SCANNER_SHA256 = "e7596460cda1ec028280f79fd7999d603c967e641acafd1d3ca8575f2fec086f"


def fastboot(*args, timeout=20):
    result = subprocess.run([str(FASTBOOT), "-s", SERIAL, *args], capture_output=True, text=True, timeout=timeout)
    output = result.stdout + result.stderr
    print(f"$ fastboot -s {SERIAL} {' '.join(args)}\n{output}", flush=True)
    if result.returncode or "FAILED" in output:
        raise RuntimeError(f"Fastboot command failed: {args!r}")
    return output


def verify_files():
    for path, expected in ((RESOURCE, RESOURCE_SHA256), (SCANNER, SCANNER_SHA256)):
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected:
            raise RuntimeError(f"{path} has unexpected SHA-256 {actual}")
    image = RESOURCE.read_bytes()
    entry = image[512:1024]
    if not entry.startswith(b"ENTRrk-kernel.dtb\0") or int.from_bytes(entry[260:264], "little") != 5 or int.from_bytes(entry[264:268], "little") != 82789:
        raise RuntimeError("Resource control FDT layout differs from the scanner's expected layout")
    dtb = image[5 * 512:5 * 512 + 82789]
    if dtb[:4] != b"\xd0\x0d\xfe\xed" or dtb[0xdc:0xe0] != b"\xf0\x41\x2d\xe9":
        raise RuntimeError("Resource control FDT or embedded loader signature changed")
    print("Red1NC resource and scanner hashes and FDT signature verified", flush=True)


def verify_device():
    devices = subprocess.run([str(FASTBOOT), "devices"], capture_output=True, text=True, timeout=10, check=True).stdout.strip().splitlines()
    if len(devices) != 1 or devices[0].split()[0] != SERIAL:
        raise RuntimeError(f"Expected only Red1NC Fastboot {SERIAL}, got {devices!r}")
    for name, expected in (("product", "product: fastboot"), ("unlocked", "unlocked: yes"), ("partition-size:resource", "partition-size:resource: 0x0000000000002000(blk)")):
        if expected not in fastboot("getvar", name):
            raise RuntimeError(f"Unexpected {name}")
    print("Red1NC signed U-Boot Fastboot identity verified", flush=True)


def extract_address(output):
    matches = re.findall(r"preboot=setenv st;fdt addr 0x([0-9A-Fa-f]{8});fdt get addr st /chosen tigerbox,stage;go \$\{st\};fastboot", output)
    if len(matches) != 1:
        raise RuntimeError("Could not read one scanner-produced preboot value; no environment write made")
    address = int(matches[0], 16)
    if not (0x64000000 <= address < 0x65BF0000 and address % 4 == 0):
        raise RuntimeError(f"Scanner did not find a valid loaded FDT: 0x{address:08x}; no environment write made")
    return address


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--activate", action="store_true", help="save the one-sector U-Boot environment after the RAM-only scanner probe")
    args = parser.parse_args()
    verify_files()
    verify_device()
    fastboot("stage", str(SCANNER), timeout=30)
    fastboot("oem", "ucmd", "go 0x65bf0000")
    fastboot("oem", "ucmd", "fdt addr 0x65bf1000")
    fastboot("oem", "ucmd", "fdt get value preboot /chosen tigerbox,preboot")
    address = extract_address(fastboot("oem", "ucmd", "printenv preboot"))
    print(f"Scanner located Red1NC control FDT at 0x{address:08x}", flush=True)
    if not args.activate:
        print("Probe only: U-Boot environment was not saved", flush=True)
        return
    fastboot("oem", "ucmd", "setenv bootcmd fastboot")
    if "bootcmd=fastboot" not in fastboot("oem", "ucmd", "printenv bootcmd"):
        raise RuntimeError("Fastboot fallback was not retained in RAM; saveenv was not called")
    fastboot("oem", "ucmd", "saveenv", timeout=30)
    print("Saved U-Boot environment; an automatic U-Boot reset and true cold boot remain to be verified", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
