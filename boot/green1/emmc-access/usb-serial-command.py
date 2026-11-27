#!/usr/bin/env python3
"""Run one command in the TigerBox USB serial shell and capture its response."""

import argparse
import fcntl
import os
from pathlib import Path
import select
import struct
import sys
import termios
import time
import tty


def run(port: Path, command: str, timeout: float) -> bytes:
    marker = f"TB_{os.getpid()}_{time.monotonic_ns()}"
    payload = (
        f"\r\nprintf '%s\\n' '{marker}_BEGIN'; "
        f"{command}; printf '%s\\n' '{marker}_END'\r\n"
    ).encode()
    fd = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    original = termios.tcgetattr(fd)
    output = bytearray()
    try:
        tty.setraw(fd)
        current = termios.tcgetattr(fd)
        current[4] = current[5] = termios.B115200
        termios.tcsetattr(fd, termios.TCSANOW, current)
        fcntl.ioctl(fd, termios.TIOCMBIS, struct.pack("i", termios.TIOCM_DTR | termios.TIOCM_RTS))
        deadline = time.monotonic() + timeout
        sent = False
        while time.monotonic() < deadline:
            if not sent:
                try:
                    os.write(fd, payload)
                    sent = True
                except BlockingIOError:
                    pass
            ready, _, _ = select.select([fd], [], [], 0.25)
            if not ready:
                continue
            try:
                chunk = os.read(fd, 4096)
            except BlockingIOError:
                continue
            if not chunk:
                continue
            output.extend(chunk)
            if (marker + "_END").encode() in output.replace(b"\r", b"").splitlines():
                return bytes(output)
        raise TimeoutError(f"No complete serial response after {timeout:g} seconds")
    finally:
        try:
            termios.tcsetattr(fd, termios.TCSANOW, original)
        except termios.error:
            # A reboot command may disconnect the USB serial device first.
            pass
        os.close(fd)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=Path, default=Path("/dev/ttyACM0"))
    parser.add_argument("--timeout", type=float, default=20)
    parser.add_argument("command", help="shell command to send to the TigerBox")
    args = parser.parse_args()
    try:
        response = run(args.port, args.command, args.timeout)
    except (OSError, TimeoutError) as error:
        parser.exit(1, f"{error}\n")
    sys.stdout.buffer.write(response)


if __name__ == "__main__":
    main()
