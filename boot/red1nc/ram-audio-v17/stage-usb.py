#!/usr/bin/env python3
"""Stage a checked file on Red1NC through its USB serial development shell."""

import argparse
import fcntl
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import select
import struct
import termios
import time
import tty


CID = b"15010038475446345206de9c4852a773"
DEFAULT_PORT = Path("/dev/ttyACM1")
HELPER = Path(__file__).resolve().parents[3] / "tools/usb-serial-command.py"


def lines(data: bytes) -> list[bytes]:
    return [line.strip() for line in data.replace(b"\r", b"").splitlines()]


def stage(source: Path, target: str, timeout: float, port: Path) -> None:
    if not re.fullmatch(r"/(?:var/)?tmp/red1nc-[a-z0-9][a-z0-9.-]*", target):
        raise ValueError("Target must be a red1nc-named file in /tmp or /var/tmp")
    size = source.stat().st_size
    if not 0 < size <= 8 * 1024 * 1024:
        raise ValueError("Source must be between 1 byte and 8 MiB")
    expected = hashlib.sha256(source.read_bytes()).hexdigest().encode()

    spec = importlib.util.spec_from_file_location("usb_serial_command", HELPER)
    assert spec and spec.loader
    usb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(usb)
    identity = usb.run(port, "cat /sys/class/block/mmcblk0/device/cid", 20)
    if CID not in lines(identity):
        raise RuntimeError("Connected eMMC CID is not Red1NC")

    nonce = f"RED1NC_STAGE_{os.getpid()}_{time.monotonic_ns()}"
    ready = f"{nonce}_READY".encode()
    done = f"{nonce}_DONE".encode()
    part = target + ".part"
    command = (
        f"umask 077; stty raw -echo; printf '%s\\n' '{ready.decode()}'; "
        f"head -c {size} >'{part}'; stty sane; "
        f"printf '%s\\n' '{done.decode()}'; sha256sum '{part}'"
    )
    fd = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    original = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        attributes = termios.tcgetattr(fd)
        attributes[4] = attributes[5] = termios.B115200
        termios.tcsetattr(fd, termios.TCSANOW, attributes)
        fcntl.ioctl(fd, termios.TIOCMBIS, struct.pack("i", termios.TIOCM_DTR | termios.TIOCM_RTS))
        os.write(fd, ("\r\n" + command + "\n").encode())
        output = bytearray()
        deadline = time.monotonic() + timeout

        def read_until(marker: bytes) -> None:
            while time.monotonic() < deadline:
                if any(line == marker or line.endswith(b"# " + marker) for line in lines(output)):
                    return
                readable, _, _ = select.select([fd], [], [], 0.25)
                if readable:
                    try:
                        output.extend(os.read(fd, 65536))
                    except BlockingIOError:
                        pass
            raise TimeoutError(f"No {marker.decode()} marker from Red1NC; received {bytes(output[-400:])!r}")

        read_until(ready)
        with source.open("rb") as handle:
            while chunk := handle.read(4096):
                view = memoryview(chunk)
                while view:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("USB transfer exceeded deadline")
                    _, writable, _ = select.select([], [fd], [], 0.25)
                    if writable:
                        try:
                            view = view[os.write(fd, view):]
                        except BlockingIOError:
                            pass
        read_until(done)
        checksum_line = expected + b"  " + part.encode()
        if checksum_line not in lines(output):
            # The checksum may arrive after the completion marker.
            read_until(checksum_line)
        if checksum_line not in lines(output):
            raise RuntimeError("Staged checksum does not match source")
    finally:
        try:
            termios.tcsetattr(fd, termios.TCSANOW, original)
        except termios.error:
            pass
        os.close(fd)

    finish = usb.run(port, f"mv '{part}' '{target}'; chmod 600 '{target}'; sha256sum '{target}'", 20)
    if expected + b"  " + target.encode() not in lines(finish):
        raise RuntimeError("Final staged file does not match source")
    print(f"Red1NC CID {CID.decode()}; staged {size} bytes to {target}; SHA-256 {expected.decode()}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target")
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--port", type=Path, default=DEFAULT_PORT)
    args = parser.parse_args()
    stage(args.source, args.target, args.timeout, args.port)


if __name__ == "__main__":
    main()
