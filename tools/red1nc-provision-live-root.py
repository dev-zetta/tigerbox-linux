#!/usr/bin/env python3
"""Provision Red1NC's mounted-on-next-boot root in one guarded RAM USB session."""

import argparse
import importlib.util
from pathlib import Path
import subprocess
import tempfile

REPO = Path(__file__).resolve().parents[1]
PASSWORD_FILE = REPO.parent / ".private/green1-root-password"
SCRIPT = REPO / "tools/red1nc-install-root-password.sh"
STAGER = REPO / "boot/red1nc/ram-audio-v17/stage-usb.py"
USB_HELPER = REPO / "tools/usb-serial-command.py"
EXPECTED_CID = b"15010038475446345206de9c4852a773"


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
    stager = load(STAGER, "red1nc_stage_usb")
    response = usb.run(args.port, "printf 'CID='; cat /sys/class/block/mmcblk0/device/cid; printf 'SIZE='; cat /sys/block/mmcblk0/size", 20)
    cleaned = response.replace(b"\r", b"").splitlines()
    if b"CID=" + EXPECTED_CID not in cleaned or b"SIZE=15269888" not in cleaned:
        raise RuntimeError("Red1NC identity or capacity precondition failed")
    if PASSWORD_FILE.stat().st_mode & 0o777 != 0o600:
        raise RuntimeError("Private password file must have mode 0600")
    password = PASSWORD_FILE.read_bytes().rstrip(b"\n")
    if not 16 <= len(password) <= 128 or any(byte in password for byte in b":\r\n\0"):
        raise RuntimeError("Unexpected private password format")
    hashed = subprocess.run(["openssl", "passwd", "-6", "-stdin"], input=password + b"\n", check=True, capture_output=True).stdout.strip()
    if not hashed.startswith(b"$6$"):
        raise RuntimeError("Could not derive SHA-512 crypt hash")
    with tempfile.TemporaryDirectory(prefix="red1nc-secret-") as dirname:
        secret = Path(dirname) / "hash"
        secret.touch(mode=0o600)
        secret.write_bytes(hashed + b"\n")
        stager.stage(secret, "/tmp/red1nc-root-hash", 30, args.port)
        stager.stage(SCRIPT, "/tmp/red1nc-provision.sh", 30, args.port)
        result = usb.run(args.port, "sh /tmp/red1nc-provision.sh", 90)
        if b"RED1NC_ROOT_PASSWORD_VERIFIED" not in result:
            raise RuntimeError("Red1NC root password install did not report verified readback")
        print("Red1NC exact CID verified; existing ext4 root password updated and read back; secret removed from device RAM")


if __name__ == "__main__":
    main()
