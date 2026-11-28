#!/usr/bin/env python3
"""Save Red1NC's scanned eMMC loader address with a Fastboot fallback."""

import argparse
import hashlib
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
FASTBOOT = Path("/home/gmax/platform-tools/fastboot")
SERIAL = "ciRj397QhipnJX4ow8apQd"
STAGE = ROOT / "tmp/red1nc/red1nc-fdt-preboot-scan-stage.bin"
STAGE_SHA256 = "bfc266d86167ef3c19c0186e9ec5d538d04835f2844da218c3a78ed8ce0b1663"
SAVED_ENV = ROOT / "tmp/red1nc/usbplug-live-env-20261128.bin"
SAVED_ENV_SHA256 = "bece912d7c830d738701c5bbdf23a52b28c7751e9ece9c1d694cf6490eff79c8"


def fastboot(*args: str) -> str:
    result = subprocess.run([str(FASTBOOT), "-s", SERIAL, *args], capture_output=True, text=True, timeout=20)
    output = result.stdout + result.stderr
    if result.returncode or "FAILED" in output or "OKAY" not in output and args[0] != "getvar":
        raise RuntimeError(f"Fastboot {' '.join(args)} failed: {output.strip()}")
    print(f"{' '.join(args)}: {output.strip()}", flush=True)
    return output


def verify() -> None:
    for path, digest in ((STAGE, STAGE_SHA256), (SAVED_ENV, SAVED_ENV_SHA256)):
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise RuntimeError(f"Unexpected SHA-256 for {path}")
    if STAGE.read_bytes()[0x1058:0x1058 + 23] != b"fastboot\0" + bytes(14):
        raise RuntimeError("Staged FDT does not start with a safe Fastboot fallback")
    devices = subprocess.run([str(FASTBOOT), "devices"], capture_output=True, text=True, timeout=10, check=True).stdout.strip().splitlines()
    if len(devices) != 1 or devices[0].split()[0] != SERIAL:
        raise RuntimeError(f"Expected only Red1NC Fastboot {SERIAL}, got {devices!r}")
    if f"serialno: {SERIAL}" not in fastboot("getvar", "serialno"):
        raise RuntimeError("Fastboot serial mismatch")
    if "unlocked: yes" not in fastboot("getvar", "unlocked"):
        raise RuntimeError("Fastboot is locked")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--activate", action="store_true", help="disabled: direct-address preboot caused a logo reset loop")
    args = parser.parse_args()
    if args.activate:
        raise RuntimeError("Disabled: direct-address preboot looped on Red1NC; its one-sector Fastboot rollback is documented")
    verify()
    if not args.activate:
        print("Historical artifact check only: no RAM stage or eMMC write")
        return


if __name__ == "__main__":
    main()
