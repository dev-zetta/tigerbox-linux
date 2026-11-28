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
PROVISIONED_IMAGE = REPO / "tmp/fleet/armbian-root-2g-provisioned.img"
PROVISIONED_PROGRESS = REPO / "tmp/red1nc/fastboot-provisioned-root-progress.json"
AUDIO_IMAGE = REPO / "tmp/red1nc/armbian-root-2g-audio-smoke-v3.img"
AUDIO_PROGRESS = REPO / "tmp/red1nc/fastboot-audio-smoke-v3-root-progress.json"
FASTBOOT = Path("/home/gmax/platform-tools/fastboot")
SERIAL = "ciRj397QhipnJX4ow8apQd"
IMAGE_SHA256 = "53461641fcafd1645620d07f2954f83f0b2a9b55acd1102e074d38095b2de163"
PROVISIONED_SHA256 = "c93db66dd7ba7a552d9ec5d5010f001d35e565cc9dae694eb82fc01a0b473746"
AUDIO_SHA256 = "675bb6e8b092821e02eac8d627f7e173f4c70e91746309453550b17f701a7d6b"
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


def verify_image(image, expected_sha256):
    if image.stat().st_size != IMAGE_SIZE:
        raise RuntimeError("Root image size changed")
    with image.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    if digest != expected_sha256:
        raise RuntimeError(f"Root image hash changed: {digest}")
    subprocess.run(["e2fsck", "-fn", str(image)], check=True, stdout=subprocess.DEVNULL)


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
    parser.add_argument("--provisioned", action="store_true", help="use the pinned 2 GiB image containing the private shared root password")
    parser.add_argument("--audio-smoke", action="store_true", help="use the pinned private Red1NC Armbian audio-test image")
    parser.add_argument("--replace-live-root", action="store_true", help="explicitly replace Red1NC's expanded live root, including its boot logs")
    args = parser.parse_args()
    if not (0 <= args.start < args.stop <= CHUNK_COUNT):
        parser.error("expected 0 <= start < stop <= 256")
    if args.provisioned and args.audio_smoke:
        parser.error("choose only one private image")
    if args.audio_smoke:
        image, expected_sha256, progress_file = AUDIO_IMAGE, AUDIO_SHA256, AUDIO_PROGRESS
    elif args.provisioned:
        image, expected_sha256, progress_file = PROVISIONED_IMAGE, PROVISIONED_SHA256, PROVISIONED_PROGRESS
    else:
        image, expected_sha256, progress_file = IMAGE, IMAGE_SHA256, PROGRESS
    if (args.provisioned or args.audio_smoke) and not args.replace_live_root:
        raise RuntimeError("Private image replaces the expanded live root and logs; pass --replace-live-root")
    if (args.provisioned or args.audio_smoke) and (image.stat().st_mode & 0o077):
        raise RuntimeError("Private image must be private (mode 0600)")
    if progress_file.exists():
        previous = json.loads(progress_file.read_text())
        if previous.get("image_sha256") != expected_sha256 or previous.get("fastboot_serial") != SERIAL or previous.get("chunk_size") != CHUNK_SIZE:
            raise RuntimeError("Progress record does not match this image and device")
        if previous.get("last_confirmed_index") == CHUNK_COUNT - 1 and not args.force_reflash:
            raise RuntimeError("All 256 ranges were already written; refusing to overwrite the root again")
        if args.start != previous.get("last_confirmed_index", -2) + 1 and not args.force_reflash:
            raise RuntimeError("Resume must begin at the next unconfirmed 8 MiB range")
    elif args.start != 0:
        raise RuntimeError("A new image transfer must begin at range zero")
    verify_image(image, expected_sha256)
    check_device()
    print(f"Red1NC root image {expected_sha256} and Fastboot identity verified; writing ranges [{args.start}, {args.stop})", flush=True)
    with image.open("rb") as source:
        for index in range(args.start, args.stop):
            source.seek(index * CHUNK_SIZE)
            data = source.read(CHUNK_SIZE)
            payload = sparse_payload(index, data)
            with tempfile.NamedTemporaryFile(prefix="red1nc-root-range-", suffix=".sparse", dir=image.parent, delete=False) as temp:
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
                    "image_sha256": expected_sha256,
                    "chunk_size": CHUNK_SIZE,
                    "last_confirmed_index": index,
                    "last_confirmed_at_utc": datetime.now(timezone.utc).isoformat(),
                    "verification": "Fastboot OKAY for sparse range; raw eMMC readback pending",
                }
                progress_file.write_text(json.dumps(progress, indent=2) + "\n")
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
