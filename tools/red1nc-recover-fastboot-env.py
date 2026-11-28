#!/usr/bin/env python3
"""Inspect Red1NC's boot area and optionally restore its safe Fastboot environment."""

import argparse
import hashlib
from pathlib import Path
import struct
import subprocess
import time


ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
XROCK = WORKSPACE / ".tigerbox-ram-build.NhuKs2/xrock-50effcef229a7e8ff85fde916e635cdd58fe8c09/xrock"
PORT = Path("/sys/bus/usb/devices/1-1")
SAFE_ENV = ROOT / "boot/red1nc/armbian-v17/red1nc-fastboot-entry.env-sector-8128.bin"
SAFE_SHA = "cbaf360a432e262a1ee96bc39f0332c267b8774a8bf5dec03351d67cd9db7599"
EXPECTED = {
    "idb_before_env": (0, 8128 * 512, "78903eb2dc9f31b276f5848eafbc693839af26c1487c1f48c31be95c4bfd62fa"),
    "parameter": (8192 * 512, 8194 * 512, "ac18add013995f2f4e1ff2c1dde5325c6ec8abc59fdb6dca08e91accd23abea0"),
    "signed_uboot": (16384 * 512, 24576 * 512, "1f224a6a88b81da472e835244ddf91c0f5089d82568fa144b1c1a41aee315483"),
    "linux_resource": (24576 * 512, 32768 * 512, "3029cbad67136250d14affac15cc761b156e81337ed27e65664edf3aca133645"),
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def rk_crc32(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte << 24
        for _ in range(8):
            crc = ((crc << 1) ^ (0x04C10DB7 if crc & 0x80000000 else 0)) & 0xFFFFFFFF
    return crc


def parse_env(raw: bytes) -> dict[bytes, bytes]:
    if len(raw) != 512 or struct.unpack_from("<I", raw)[0] != rk_crc32(raw[4:]):
        raise RuntimeError("Environment sector size or Rockchip CRC is invalid")
    result = {}
    for entry in raw[4:].split(b"\0"):
        if not entry:
            break
        key, value = entry.split(b"=", 1)
        if key in result:
            raise RuntimeError("Environment contains duplicate keys")
        result[key] = value
    return result


def mode() -> tuple[str, str]:
    vendor = (PORT / "idVendor").read_text().strip()
    product = (PORT / "idProduct").read_text().strip()
    name = (PORT / "product").read_text().strip()
    devnum = (PORT / "devnum").read_text().strip()
    if (vendor, product, name) != ("2207", "310c", "USB-MSC"):
        raise RuntimeError(f"Expected Red1NC RAM USBplug on direct port 1-1, got {vendor}:{product} {name}")
    peers = [p for p in Path("/sys/bus/usb/devices").iterdir() if (p / "idVendor").is_file() and (p / "idVendor").read_text().strip() == "2207"]
    if len(peers) != 1 or peers[0] != PORT:
        raise RuntimeError(f"Expected one Rockchip device on {PORT}, got {peers}")
    return devnum, name


def xrock(*args: str, timeout: int, output: Path | None = None) -> None:
    call = [str(XROCK), "flash", *args]
    result = subprocess.run(call, capture_output=True, text=True, timeout=timeout)
    log = result.stdout + result.stderr
    if result.returncode or "error" in log.lower() or "failed" in log.lower():
        raise RuntimeError(f"xrock {' '.join(args)} failed: {log.strip()}")
    if output is not None and not output.exists():
        raise RuntimeError(f"xrock did not create {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restore", action="store_true", help="write one safe Fastboot environment sector after inspection")
    parser.add_argument("--expected-current-env-sha", help="required for --restore; printed by an earlier inspection")
    args = parser.parse_args()
    if args.restore and (not args.expected_current_env_sha or len(args.expected_current_env_sha) != 64):
        parser.error("--restore requires --expected-current-env-sha")
    safe = SAFE_ENV.read_bytes()
    if sha(safe) != SAFE_SHA:
        raise RuntimeError("Safe Fastboot sector hash differs from pinned file")
    safe_values = parse_env(safe)
    if safe_values.get(b"bootcmd") != b"fastboot" or safe_values.get(b"preboot") != b"fastboot" or safe_values.get(b"fastboot_unlocked") != b"1":
        raise RuntimeError("Safe environment contents differ from expected recovery settings")
    if not XROCK.is_file():
        raise RuntimeError("Pinned xrock binary is absent")
    devnum, _ = mode()
    capture_dir = ROOT / "tmp/red1nc"
    capture_dir.mkdir(parents=True, exist_ok=True)
    capture = capture_dir / f"red1nc-recovery-first32m-{int(time.time())}.img"
    xrock("read", "0", "65536", str(capture), timeout=120, output=capture)
    image = capture.read_bytes()
    if len(image) != 32 * 1024 * 1024:
        raise RuntimeError(f"First-32-MiB read was short: {len(image)} bytes")
    for name, (start, end, expected) in EXPECTED.items():
        actual = sha(image[start:end])
        if actual != expected:
            raise RuntimeError(f"{name} fingerprint mismatch: {actual}")
    current = image[8128 * 512:8129 * 512]
    values = parse_env(current)
    current_sha = sha(current)
    print(f"Red1NC verified USBplug devnum {devnum}; first-32-MiB capture {capture}; environment SHA-256 {current_sha}", flush=True)
    for key in (b"bootcmd", b"preboot", b"fastboot_unlocked"):
        print(f"{key.decode()}={values.get(key, b'<missing>').decode('ascii', 'replace')}", flush=True)
    if not args.restore:
        print("Inspection only; no eMMC write", flush=True)
        return
    if current_sha != args.expected_current_env_sha:
        raise RuntimeError("Current environment differs from inspected expected SHA; no write")
    if values.get(b"fastboot_unlocked") != b"1" or values.get(b"bootcmd") not in (b"bootrk", b"fastboot"):
        raise RuntimeError("Current environment has unexpected recovery settings; no write")
    if mode()[0] != devnum:
        raise RuntimeError("USBplug session changed before write")
    xrock("write", "8128", str(SAFE_ENV), timeout=30)
    readback = capture.with_suffix(".env-readback.bin")
    xrock("read", "8128", "1", str(readback), timeout=30, output=readback)
    if readback.read_bytes() != safe:
        raise RuntimeError("Environment readback did not match safe Fastboot sector; do not reboot")
    print(f"RED1NC_FASTBOOT_ENV_RESTORED: one sector at LBA 8128, SHA-256 {SAFE_SHA}", flush=True)


if __name__ == "__main__":
    main()
