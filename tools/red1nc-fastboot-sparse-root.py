#!/usr/bin/env python3
"""Resume a guarded Red1NC root flash with one 8 MiB sparse range per command."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

REPO = Path(__file__).resolve().parents[1]
IMAGE = REPO / "tmp/red1nc/armbian-root-2g.img"
PROGRESS = REPO / "tmp/red1nc/fastboot-sparse-root-progress.json"
FASTBOOT = Path("/home/gmax/platform-tools/fastboot")
SERIAL = "ciRj397QhipnJX4ow8apQd"
IMAGE_SHA256 = "53461641fcafd1645620d07f2954f83f0b2a9b55acd1102e074d38095b2de163"
IMAGE_SIZE = 2 * 1024 * 1024 * 1024
CHUNK_SIZE = 8 * 1024 * 1024
BLOCK_SIZE = 4096
CHUNK_COUNT = IMAGE_SIZE // CHUNK_SIZE


def run_fastboot(*args):
    result = subprocess.run([str(FASTBOOT), "-s", SERIAL, *args], capture_output=True, text=True, timeout=30)
    return result.returncode, result.stdout + result.stderr


def check_device():
    result = subprocess.run([str(FASTBOOT), "devices"], capture_output=True, text=True, timeout=10, check=True)
    expected = f"{SERIAL}\t Android Fastboot Interface"
    if result.stdout.strip() != expected:
        raise RuntimeError(f"Unexpected Fastboot device list: {result.stdout!r}")
    for name, expected_text in (
        ("product", "product: fastboot"),
        ("unlocked", "unlocked: yes"),
        ("partition-size:root", "partition-size:root: 0x00000000ffffffff(blk)"),
        ("partition-size:resource", "partition-size:resource: 0x0000000000002000(blk)"),
        ("partition-size:uboot", "partition-size:uboot: 0x0000000000002000(blk)"),
    ):
        code, output = run_fastboot("getvar", name)
        if code or expected_text not in output:
            raise RuntimeError(f"Unexpected {name}: {output.strip()}")


def verify_image():
    if IMAGE.stat().st_size != IMAGE_SIZE:
        raise RuntimeError("Root image size changed")
    digest = hashlib.file_digest(IMAGE.open("rb"), "sha256").hexdigest()
    if digest != IMAGE_SHA256:
        raise RuntimeError(f"Root image hash changed: {digest}")
    subprocess.run(["e2fsck", "-fn", str(IMAGE)], check=True, stdout=subprocess.DEVNULL)


def sparse_payload(index, data):
    assert len(data) == CHUNK_SIZE and index in range(CHUNK_COUNT)
    skip_blocks = index * (CHUNK_SIZE // BLOCK_SIZE)
    raw_blocks = len(data) // BLOCK_SIZE
    total_chunks = 2 if skip_blocks else 1
    header = struct.pack("<IHHHHIIII", 0xED26FF3A, 1, 0, 28, 12, BLOCK_SIZE, skip_blocks + raw_blocks, total_chunks, 0)
    skip = struct.pack("<HHII", 0xCAC3, 0, skip_blocks, 12) if skip_blocks else b""
    raw = struct.pack("<HHII", 0xCAC1, 0, raw_blocks, 12 + len(data))
    return header + skip + raw + data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("start", type=int, help="first 8 MiB range to write, 0 through 255")
    parser.add_argument("stop", type=int, help="exclusive last 8 MiB range, 1 through 256")
    parser.add_argument("--force-reflash", action="store_true", help="allow overwriting Red1NC's already booted and resized filesystem")
    args = parser.parse_args()
    if not (0 <= args.start < args.stop <= CHUNK_COUNT):
        parser.error("expected 0 <= start < stop <= 256")
    if PROGRESS.exists() and not args.force_reflash:
        previous = json.loads(PROGRESS.read_text())
        if previous.get("last_confirmed_index") == CHUNK_COUNT - 1:
            raise RuntimeError("All 256 ranges were already written and Red1NC has booted Armbian; refusing to overwrite its resized filesystem")
    verify_image()
    check_device()
    print(f"Red1NC root image and Fastboot identity verified; writing ranges [{args.start}, {args.stop})", flush=True)
    with IMAGE.open("rb") as source:
        for index in range(args.start, args.stop):
            source.seek(index * CHUNK_SIZE)
            data = source.read(CHUNK_SIZE)
            payload = sparse_payload(index, data)
            with tempfile.NamedTemporaryFile(prefix="red1nc-root-range-", suffix=".sparse", dir=IMAGE.parent, delete=False) as temp:
                temp.write(payload)
                temp.flush()
                os.fsync(temp.fileno())
                staged = Path(temp.name)
            try:
                code, output = run_fastboot("flash", "root", str(staged))
                if code or "Writing 'root'" not in output or "OKAY" not in output.split("Writing 'root'", 1)[1]:
                    raise RuntimeError(f"range {index} failed; retry this same range after checking the connection:\n{output}")
                progress = {
                    "device": "Red1NC",
                    "fastboot_serial": SERIAL,
                    "image_sha256": IMAGE_SHA256,
                    "chunk_size": CHUNK_SIZE,
                    "last_confirmed_index": index,
                    "last_confirmed_at_utc": datetime.now(timezone.utc).isoformat(),
                    "verification": "Fastboot OKAY for sparse range; raw eMMC readback pending",
                }
                PROGRESS.write_text(json.dumps(progress, indent=2) + "\n")
                if index == args.start or index % 8 == 7 or index + 1 == args.stop:
                    print(f"Confirmed Fastboot range {index + 1}/{CHUNK_COUNT}", flush=True)
            finally:
                staged.unlink(missing_ok=True)
    print("Requested ranges sent successfully; eMMC readback and boot verification still required", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
