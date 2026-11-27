#!/usr/bin/env python3
"""Write Green1's single resource-stub sector via checked ASCII base64 over USB."""

import argparse
import base64
import hashlib
import importlib.util
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
USB_HELPER = HERE / "usb-serial-command.py"
CID = "15010038475446345206f710fe168895"
LBA = 24581


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("restore", "boot"))
    parser.add_argument("prefix", type=Path, help="output prefix passed to build-armbian-tail.py")
    args = parser.parse_args()
    manifest = json.loads(args.prefix.with_suffix(".json").read_text())
    assert manifest["target_emmc_cid"] == CID and manifest["patch_physical_lba"] == LBA
    if args.phase == "restore":
        resource = (HERE / "green1-resource-stub-4m.img").read_bytes()
        assert sha256(resource) == manifest["current_resource_sha256"]
        sector = resource[5 * 512:6 * 512]
    else:
        sector = args.prefix.with_suffix(".patch-sector-512.bin").read_bytes()
        assert sha256(sector) == manifest["patch_sector_sha256"]
    assert len(sector) == 512
    expected = sha256(sector)
    encoded = base64.b64encode(sector).decode("ascii")
    assert all(c.isalnum() or c in "+/=" for c in encoded)

    spec = importlib.util.spec_from_file_location("usb_serial_command", USB_HELPER)
    assert spec is not None and spec.loader is not None
    usb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(usb)

    port = Path("/dev/ttyACM0")
    usb.run(port, ": >/tmp/green1-sector-checked.b64", 20)
    for offset in range(0, len(encoded), 128):
        chunk = encoded[offset:offset + 128]
        usb.run(port, f"printf %s '{chunk}' >>/tmp/green1-sector-checked.b64", 20)
    verify = usb.run(port, "base64 -d /tmp/green1-sector-checked.b64 >/tmp/green1-sector-checked.bin; sha256sum /tmp/green1-sector-checked.bin; wc -c /tmp/green1-sector-checked.bin", 20)
    verify_lines = [line.strip() for line in verify.replace(b"\r", b"").splitlines()]
    if f"{expected}  /tmp/green1-sector-checked.bin".encode() not in verify_lines or b"512 /tmp/green1-sector-checked.bin" not in verify_lines:
        raise RuntimeError(f"Decoded sector does not match host: {verify[-500:]!r}")

    if args.phase == "boot":
        current = usb.run(port, "dd if=/dev/mmcblk0 bs=4096 skip=3072 count=1024 status=none | sha256sum", 60)
        current_lines = [line.strip() for line in current.replace(b"\r", b"").splitlines()]
        if f'{manifest["current_resource_sha256"]}  -'.encode() not in current_lines:
            raise RuntimeError("Current 4 MiB resource does not match the saved rollback image")

    command = (
        f'if [ "$(cat /sys/class/block/mmcblk0/device/cid)" = {CID} ] '
        '&& [ "$(cat /sys/class/block/mmcblk0/size)" = 15269888 ] '
        '&& [ "$(cat /sys/block/mmcblk0/force_ro)" = 0 ]; then '
        f'dd if=/tmp/green1-sector-checked.bin of=/dev/mmcblk0 bs=512 seek={LBA} count=1 conv=fsync,notrunc 2>&1; '
        'printf "GREEN1_SECTOR_WRITE_EXIT=%s\\n" "$?"; '
        'else printf "GREEN1_SECTOR_WRITE_DENIED\\n"; fi'
    )
    output = usb.run(port, command, 40)
    print(output.decode("utf-8", "backslashreplace"))
    output_lines = [line.strip() for line in output.replace(b"\r", b"").splitlines()]
    if b"GREEN1_SECTOR_WRITE_EXIT=0" not in output_lines:
        raise RuntimeError("Green1 sector write did not report success; check live readback")
    readback = usb.run(port, f"dd if=/dev/mmcblk0 bs=512 skip={LBA} count=1 status=none | sha256sum", 20)
    readback_lines = [line.strip() for line in readback.replace(b"\r", b"").splitlines()]
    if f"{expected}  -".encode() not in readback_lines:
        raise RuntimeError("Green1 sector readback differs from prepared sector")
    print(json.dumps({"phase": args.phase, "physical_lba": LBA, "sector_sha256": expected}))


if __name__ == "__main__":
    main()
