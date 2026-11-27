#!/usr/bin/env python3
"""Stream the checked Red1NC Armbian root image to eMMC over the RAM USB shell."""

import fcntl
import hashlib
import importlib.util
import os
from pathlib import Path
import select
import struct
import termios
import time
import tty


ROOT = Path(__file__).resolve().parents[3]
PORT = Path("/dev/ttyACM1")
SOURCE = ROOT / "tmp/red1nc/armbian-root-2g.img.gz"
HELPER = ROOT / "tools/usb-serial-command.py"
CID = b"15010038475446345206de9c4852a773"
COMPRESSED_SHA = "3c0b40c66a4ceb4f46543833c1d26af89fd8f74e7aa0961332eaa5366b5f033d"
ROOT_SHA = "53461641fcafd1645620d07f2954f83f0b2a9b55acd1102e074d38095b2de163"
UBOOT_SHA = b"1f224a6a88b81da472e835244ddf91c0f5089d82568fa144b1c1a41aee315483"
PARAMETER_SHA = b"a9269a49ab0ce79ce68fa4278905cdb6aec0d89bab370e714fd208ca85cd34c5"
ENV_SHA = b"831de6dcbee70e367d20a5641b93cc63bf4637c7b28585e7c8572712f43ae275"
TAIL_SHA = b"8af9103e12dd49c35f984e653545b1284ecb9a650b065b73bfc947ae2f867ae1"
RESOURCE_SHA = b"3029cbad67136250d14affac15cc761b156e81337ed27e65664edf3aca133645"


def lines(data: bytes) -> list[bytes]:
    return [line.strip() for line in data.replace(b"\r", b"").splitlines()]


def shell():
    spec = importlib.util.spec_from_file_location("usb_serial_command", HELPER)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def observed(usb, command: str, expected: bytes, timeout: float = 60) -> None:
    answer = usb.run(PORT, command, timeout)
    if expected not in lines(answer):
        raise RuntimeError(f"Red1NC preflight failed: {command}: {answer[-800:]!r}")


def main() -> None:
    if SOURCE.stat().st_size != 461270798:
        raise RuntimeError("Compressed image size changed")
    with SOURCE.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    if digest != COMPRESSED_SHA:
        raise RuntimeError("Compressed image SHA-256 changed")
    usb = shell()
    observed(usb, "cat /sys/class/block/mmcblk0/device/cid", CID)
    observed(usb, "cat /sys/block/mmcblk0/size", b"15269888")
    observed(usb, "cat /sys/block/mmcblk0/mmcblk0p2/start", b"32768")
    observed(usb, "cat /sys/block/mmcblk0/mmcblk0p2/size", b"15220736")
    observed(usb, "dd if=/dev/mmcblk0 bs=1M skip=8 count=4 2>/dev/null | sha256sum", UBOOT_SHA + b"  -", 90)
    observed(usb, "dd if=/dev/mmcblk0 bs=512 skip=8192 count=8 2>/dev/null | sha256sum", PARAMETER_SHA + b"  -")
    observed(usb, "dd if=/dev/mmcblk0 bs=512 skip=8128 count=1 2>/dev/null | sha256sum", ENV_SHA + b"  -")
    observed(usb, "dd if=/dev/mmcblk0p3 bs=1M count=8 2>/dev/null | sha256sum", TAIL_SHA + b"  -")
    observed(usb, "dd if=/dev/mmcblk0 bs=1M skip=12 count=4 2>/dev/null | sha256sum", RESOURCE_SHA + b"  -")
    observed(usb, "cat /sys/block/mmcblk0/force_ro", b"1")
    print("Red1NC CID, disk geometry, factory U-Boot/environment/parameter, installed tail/resource and root source verified", flush=True)

    size = SOURCE.stat().st_size
    nonce = f"RED1NC_ROOT_{os.getpid()}_{time.monotonic_ns()}"
    ready = f"{nonce}_READY".encode()
    done = f"{nonce}_DONE".encode()
    command = (
        "echo 0 >/sys/block/mmcblk0/force_ro; blockdev --setrw /dev/mmcblk0; "
        "blockdev --setrw /dev/mmcblk0p2; "
        f"stty raw -echo; printf '%s\\n' '{ready.decode()}'; "
        f"head -c {size} | gzip -dc | "
        "dd of=/dev/mmcblk0p2 bs=1M count=2048 conv=fsync "
        "2>/tmp/red1nc-root-dd.log; rc=$?; stty sane; "
        f"printf '%s %s\\n' '{done.decode()}' \"$rc\"; "
        "cat /tmp/red1nc-root-dd.log"
    )
    fd = os.open(PORT, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    original = termios.tcgetattr(fd)
    output = bytearray()
    deadline = time.monotonic() + 1800
    try:
        tty.setraw(fd)
        attrs = termios.tcgetattr(fd)
        attrs[4] = attrs[5] = termios.B115200
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        fcntl.ioctl(fd, termios.TIOCMBIS, struct.pack("i", termios.TIOCM_DTR | termios.TIOCM_RTS))
        os.write(fd, ("\r\n" + command + "\n").encode())

        def wait_line(wanted: bytes) -> None:
            while time.monotonic() < deadline:
                if wanted in lines(output):
                    return
                readable, _, _ = select.select([fd], [], [], 0.5)
                if readable:
                    try:
                        output.extend(os.read(fd, 65536))
                    except BlockingIOError:
                        pass
            raise TimeoutError(f"No {wanted!r} from Red1NC; output tail {bytes(output[-800:])!r}")

        wait_line(ready)
        transferred = 0
        next_report = 10
        with SOURCE.open("rb") as source:
            while chunk := source.read(32768):
                view = memoryview(chunk)
                while view:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Red1NC root stream exceeded 30 minutes")
                    readable, writable, _ = select.select([fd], [fd], [], 0.5)
                    if readable:
                        try:
                            output.extend(os.read(fd, 65536))
                        except BlockingIOError:
                            pass
                    if writable:
                        try:
                            n = os.write(fd, view)
                            view = view[n:]
                            transferred += n
                        except BlockingIOError:
                            pass
                percent = transferred * 100 // size
                if percent >= next_report:
                    print(f"Red1NC root transfer: {percent}%", flush=True)
                    next_report += 10
        wait_line(done + b" 0")
        print("Red1NC compressed stream consumed; reading eMMC back for SHA-256 verification", flush=True)
    finally:
        try:
            termios.tcsetattr(fd, termios.TCSANOW, original)
        except termios.error:
            pass
        os.close(fd)

    try:
        observed(usb, "dd if=/dev/mmcblk0p2 bs=1M count=2048 2>/dev/null | sha256sum", ROOT_SHA.encode() + b"  -", 300)
        print(f"RED1NC_ROOT_VERIFIED SHA-256 {ROOT_SHA}", flush=True)
    finally:
        usb.run(PORT, "sync; echo 1 >/sys/block/mmcblk0/force_ro; cat /sys/block/mmcblk0/force_ro", 30)


if __name__ == "__main__":
    main()
