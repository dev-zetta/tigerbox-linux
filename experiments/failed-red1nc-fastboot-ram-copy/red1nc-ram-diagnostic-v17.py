#!/usr/bin/env python3
"""Stage Green1's known v17 diagnostic kernel to Red1NC in small RAM chunks."""

import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

REPO = Path(__file__).resolve().parents[1]
FASTBOOT = Path("/home/gmax/platform-tools/fastboot")
SERIAL = "ciRj397QhipnJX4ow8apQd"
KERNEL = REPO / "boot/green1/armbian-v17-audio/green1-armbian-v17-audio.uImage"
KERNEL_HASH = "81dce8629c03faacc5436d0f8f8dcc25a38f194c7d98eaf28bd6594e0c148ee3"
DTB = REPO / "boot/green1/armbian-v17-audio/green1.dtb"
DTB_HASH = "eb0463a184fe5d2068d325e0c7531a4d042799a9505aee2cfa2e04248108a2d4"
COPY_SOURCE = REPO / "boot/red1nc/armbian-v17/uboot-ram-copy.S"
BOOT_SOURCE = REPO / "boot/red1nc/armbian-v17/uboot-ram-bootm.S"
WORK = REPO / "tmp/red1nc/fastboot-diagnostic"
CHUNK = 1 << 20


def check_file(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise RuntimeError(f"Unexpected SHA-256: {path}")


def run_fastboot(*args):
    result = subprocess.run([str(FASTBOOT), "-s", SERIAL, *args], capture_output=True, text=True, timeout=30)
    output = result.stdout + result.stderr
    print(f"Fastboot {args[0]}: {output.strip()}", flush=True)
    if result.returncode or "FAILED" in output:
        raise RuntimeError(f"Fastboot {args[0]} failed")


def build_copy(data, destination, name):
    if not data or len(data) % 4:
        raise RuntimeError("Copy chunk must contain a positive whole number of words")
    obj = WORK / (name + ".o")
    raw = WORK / (name + ".raw")
    payload = WORK / (name + ".bin")
    subprocess.run(["arm-none-eabi-as", "-mcpu=cortex-a7", f"--defsym=DESTINATION=0x{destination:x}", f"--defsym=WORD_COUNT={len(data)//4}", "-o", str(obj), str(COPY_SOURCE)], check=True)
    subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", str(obj), str(raw)], check=True)
    code = raw.read_bytes()
    if len(code) > 256:
        raise RuntimeError("Copy stub exceeded its fixed 256-byte header")
    payload.write_bytes(code + bytes(256 - len(code)) + data)
    return payload


def main():
    raise RuntimeError("Retired after first RAM copy stalled Red1NC Fastboot; see README.md")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boot", action="store_true", help="run the RAM handoff after staging all chunks")
    args = parser.parse_args()
    check_file(KERNEL, KERNEL_HASH)
    check_file(DTB, DTB_HASH)
    kernel = KERNEL.read_bytes()
    dtb = DTB.read_bytes()
    if kernel[:4] != b"\x27\x05\x19\x56" or dtb[:4] != b"\xd0\x0d\xfe\xed":
        raise RuntimeError("Kernel or DTB header is invalid")
    devices = subprocess.run([str(FASTBOOT), "devices"], capture_output=True, text=True, timeout=10, check=True).stdout.strip().splitlines()
    if len(devices) != 1 or devices[0].split()[0] != SERIAL:
        raise RuntimeError(f"Expected only Red1NC Fastboot, got {devices!r}")
    WORK.mkdir(parents=True, exist_ok=True)
    for name, data, base in (("kernel", kernel, 0x64000000), ("dtb", dtb, 0x64800000)):
        for index, start in enumerate(range(0, len(data), CHUNK)):
            piece = data[start:start + CHUNK]
            stage = build_copy(piece, base + start, f"{name}-{index}")
            print(f"Staging {name} chunk {index}: {len(piece)} bytes to 0x{base+start:08x}; SHA-256 {hashlib.sha256(piece).hexdigest()}", flush=True)
            run_fastboot("stage", str(stage))
            run_fastboot("oem", "ucmd", "go 0x65bf0000")
    obj = WORK / "bootm.o"
    stub = WORK / "bootm.bin"
    subprocess.run(["arm-none-eabi-as", "-mcpu=cortex-a7", "-o", str(obj), str(BOOT_SOURCE)], check=True)
    subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", str(obj), str(stub)], check=True)
    if stub.stat().st_size > 256:
        raise RuntimeError("Boot stub unexpectedly changed size")
    run_fastboot("stage", str(stub))
    print(f"Staged 188-byte RAM bootm stub; kernel and FDT are in the proven eMMC-loader addresses. Boot requested: {args.boot}", flush=True)
    if args.boot:
        run_fastboot("oem", "ucmd", "go 0x65bf0000")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
