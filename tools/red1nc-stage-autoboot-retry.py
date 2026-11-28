#!/usr/bin/env python3
"""Inspect the archived Red1NC two-address preboot attempt without activating it."""

import argparse
import hashlib
from pathlib import Path
import struct
import subprocess
import sys

REPO = Path(__file__).resolve().parents[1]
FASTBOOT = Path("/home/gmax/platform-tools/fastboot")
SERIAL = "ciRj397QhipnJX4ow8apQd"
SAVED_ENV = REPO / "tmp/red1nc/usbplug-live-env-20261128.bin"
SAVED_ENV_SHA256 = "bece912d7c830d738701c5bbdf23a52b28c7751e9ece9c1d694cf6490eff79c8"
STAGE = REPO / "tmp/red1nc/red1nc-autoboot-retry-fdt-stage.bin"
PREBOOT = (
    "setenv st;fdt addr 0x65743440;fdt get addr st /chosen tigerbox,stage;go ${st};"
    "setenv st;fdt addr 0x65743080;fdt get addr st /chosen tigerbox,stage;go ${st};fastboot"
)


def be32(value):
    return struct.pack(">I", value)


def padded(value):
    return value + bytes((-len(value)) % 4)


def build_stage():
    command = PREBOOT.encode("ascii") + b"\0"
    root = be32(1) + padded(b"\0")
    chosen = be32(1) + padded(b"chosen\0")
    prop = be32(3) + be32(len(command)) + be32(0) + padded(command)
    structure = root + chosen + prop + be32(2) + be32(2) + be32(9)
    strings = b"tigerbox,preboot\0"
    strings_offset = 56 + len(structure)
    header = b"".join(map(be32, (
        0xD00DFEED, strings_offset + len(strings), 56, strings_offset,
        40, 17, 16, 0, len(strings), len(structure),
    )))
    fdt = header + bytes(16) + structure + strings
    if fdt[0x58:0x58 + len(command)] != command:
        raise RuntimeError("Staged FDT property offset is wrong")
    stage = bytes(0x1000) + fdt
    STAGE.write_bytes(stage)
    return hashlib.sha256(stage).hexdigest()


def fastboot(*args):
    result = subprocess.run([str(FASTBOOT), "-s", SERIAL, *args], capture_output=True, text=True, timeout=30)
    output = result.stdout + result.stderr
    if result.returncode or "FAILED" in output or "OKAY" not in output:
        raise RuntimeError(f"Fastboot {' '.join(args)} failed: {output.strip()}")
    return output


def verify_identity():
    devices = subprocess.run([str(FASTBOOT), "devices"], capture_output=True, text=True, timeout=10, check=True)
    if devices.stdout.strip() != f"{SERIAL}\t Android Fastboot Interface":
        raise RuntimeError(f"Unexpected Fastboot device: {devices.stdout!r}")
    for name, expected in (("product", "product: fastboot"), ("unlocked", "unlocked: yes")):
        result = subprocess.run([str(FASTBOOT), "-s", SERIAL, "getvar", name], capture_output=True, text=True, timeout=10)
        if result.returncode or expected not in result.stdout + result.stderr:
            raise RuntimeError(f"Unexpected Fastboot {name}: {result.stdout + result.stderr}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--activate", action="store_true", help="disabled: direct-address preboot caused a logo reset loop")
    args = parser.parse_args()
    if args.activate:
        raise RuntimeError("Disabled: direct-address preboot looped on Red1NC; use the documented Fastboot recovery state")
    saved = SAVED_ENV.read_bytes()
    if len(saved) != 512 or hashlib.sha256(saved).hexdigest() != SAVED_ENV_SHA256:
        raise RuntimeError("Saved Red1NC environment is missing or changed")
    if b"preboot=setenv st;fdt addr 0x65743080;" not in saved or b"fastboot_unlocked=1\0" not in saved:
        raise RuntimeError("Saved Red1NC environment has unexpected entries")
    digest = build_stage()
    print(f"RAM stage SHA-256 {digest}; saved environment SHA-256 {SAVED_ENV_SHA256}", flush=True)
    print(f"Proposed preboot: {PREBOOT}", flush=True)
    if not args.activate:
        print("Dry run only: no device command or eMMC write", flush=True)
        return
    verify_identity()
    fastboot("stage", str(STAGE))
    fastboot("oem", "ucmd", "fdt addr 0x65bf1000")
    fastboot("oem", "ucmd", "fdt get value preboot /chosen tigerbox,preboot")
    fastboot("oem", "ucmd", "saveenv")
    print("U-Boot accepted the staged preboot and saveenv; raw sector readback and cold boot are still required", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
