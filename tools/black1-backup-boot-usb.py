#!/usr/bin/env python3
"""Read Black1's complete factory boot partition through its USB shell."""

import base64
import hashlib
import importlib.util
from pathlib import Path
import re


REPO = Path(__file__).resolve().parents[1]
HELPER = REPO / "boot/green1/emmc-access/usb-serial-command.py"
CID = b"15010038475446345206c14ff47e97e3"
PORT = Path("/dev/ttyACM1")
START_LBA = 0x16000
SECTORS = 0xA000
CHUNK_SECTORS = 512  # 256 KiB per bounded USB response
OUTPUT = REPO / "tmp/black1/stock-boot-p6.img"


def main() -> None:
    spec = importlib.util.spec_from_file_location("usb_serial_command", HELPER)
    assert spec and spec.loader
    usb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(usb)
    identity = usb.run(PORT, "cat /sys/class/block/mmcblk0/device/cid; cat /sys/block/mmcblk0/force_ro", 10)
    lines = identity.replace(b"\r", b"").splitlines()
    assert CID in lines and b"1" in lines

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    with OUTPUT.open("xb") as target:
        for offset in range(0, SECTORS, CHUNK_SECTORS):
            count = min(CHUNK_SECTORS, SECTORS - offset)
            command = (
                f"busybox dd if=/dev/mmcblk0 bs=512 skip={START_LBA + offset} "
                f"count={count} 2>/dev/null | busybox base64 -w 0; echo"
            )
            response = usb.run(PORT, command, 45)
            wanted = count * 512
            payloads = [line for line in response.replace(b"\r", b"").splitlines()
                        if len(line) >= wanted * 4 // 3
                        and re.fullmatch(rb"[A-Za-z0-9+/=]+", line)]
            assert len(payloads) == 1, f"Chunk {offset}: no complete base64 payload"
            data = base64.b64decode(payloads[0], validate=True)
            assert len(data) == wanted, f"Chunk {offset}: wrong length"
            target.write(data)
            digest.update(data)
            print(f"{offset + count}/{SECTORS} sectors", flush=True)

    assert OUTPUT.stat().st_size == SECTORS * 512
    assert OUTPUT.read_bytes()[:16384] == (REPO / "tmp/black1/stock-boot-header-page.bin").read_bytes()
    remote = usb.run(PORT, f"busybox dd if=/dev/mmcblk0 bs=512 skip={START_LBA} count={SECTORS} 2>/dev/null | sha256sum", 60)
    remote_hashes = [line.split()[0] for line in remote.replace(b"\r", b"").splitlines()
                     if re.fullmatch(rb"[0-9a-f]{64}\s+[-*]", line)]
    assert remote_hashes == [digest.hexdigest().encode()], "Remote SHA-256 mismatch"
    print(f"{OUTPUT}: {OUTPUT.stat().st_size} bytes, SHA-256 {digest.hexdigest()}")


if __name__ == "__main__":
    main()
