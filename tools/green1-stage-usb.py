#!/usr/bin/env python3
"""Stage a checksummed file on Green1 through its development USB serial shell."""

import argparse
import base64
import fcntl
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import secrets
import select
import struct
import termios
import time
import tty


CID = "15010038475446345206f710fe168895"
HELPER = Path(__file__).resolve().parents[1] / "boot/green1/emmc-access/usb-serial-command.py"
RECEIVER = r'''
import hashlib, os, sys, termios, tty
from pathlib import Path
size=int(sys.argv[1]); expected=sys.argv[2]; nonce=sys.argv[3]; name=sys.argv[4]
fd=os.open('/dev/ttyGS0', os.O_RDWR|os.O_NOCTTY)
old=termios.tcgetattr(fd)
path=Path('/var/tmp')/name
out=None
Path('/var/tmp/green1-usb-receiver-stage.txt').write_text(nonce+':started\n')
try:
    if Path('/sys/class/block/mmcblk0/device/cid').read_text().strip()!='15010038475446345206f710fe168895': raise RuntimeError('wrong device')
    if path.exists(): raise RuntimeError('target exists')
    if os.statvfs('/var/tmp').f_bavail*os.statvfs('/var/tmp').f_frsize < size+1048576: raise RuntimeError('insufficient space')
    out=os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
    Path('/var/tmp/green1-usb-receiver-stage.txt').write_text(nonce+':file-open\n')
    tty.setraw(fd)
    termios.tcflush(fd, termios.TCIFLUSH)
    while True:
        control=os.read(fd,1)
        if control==b'\x00': os.write(fd, ('\nREADY:'+nonce+'\n').encode())
        elif control==b'\x02': break
    Path('/var/tmp/green1-usb-receiver-stage.txt').write_text(nonce+':ready-sent\n')
    digest=hashlib.sha256(); left=size
    while left:
        block=os.read(fd,min(left,65536))
        if not block: raise RuntimeError('USB stream ended')
        digest.update(block); left-=len(block)
        view=memoryview(block)
        while view: view=view[os.write(out,view):]
    os.fsync(out); os.close(out); out=None
    if digest.hexdigest()!=expected: raise RuntimeError('SHA-256 mismatch')
    Path('/var/tmp/green1-usb-receiver-stage.txt').write_text(nonce+':verified\n')
    os.write(fd, ('\nDONE:'+nonce+':'+digest.hexdigest()+'\n').encode())
except Exception as error:
    Path('/var/tmp/green1-usb-receiver-stage.txt').write_text(nonce+':error:'+str(error)+'\n')
    if out is not None: os.close(out)
    path.unlink(missing_ok=True)
    os.write(fd, ('\nFAIL:'+nonce+':'+str(error)+'\n').encode())
finally:
    termios.tcsetattr(fd,termios.TCSANOW,old); os.close(fd)
'''


def wait_for(fd: int, prefix: bytes, deadline: float, pulse: bytes = b"") -> bytes:
    output = bytearray()
    next_pulse = 0.0
    while time.monotonic() < deadline:
        if pulse and time.monotonic() >= next_pulse:
            os.write(fd, pulse)
            next_pulse = time.monotonic() + 0.75
        ready, _, _ = select.select([fd], [], [], 0.25)
        if not ready:
            continue
        try:
            chunk = os.read(fd, 65536)
        except BlockingIOError:
            continue
        if not chunk:
            continue
        output.extend(chunk)
        for line in output.replace(b"\r", b"").splitlines():
            if line.startswith(b"FAIL:"):
                raise RuntimeError(line.decode("utf-8", "replace"))
            if line.startswith(prefix):
                return line
    raise TimeoutError(f"Missing USB transfer marker {prefix!r}; last output: {output[-240:]!r}")


def send_all(fd: int, data: bytes, deadline: float) -> None:
    position = 0
    while position < len(data):
        if time.monotonic() >= deadline:
            raise TimeoutError(f"USB transfer stopped after {position}/{len(data)} bytes")
        _, writable, _ = select.select([], [fd], [], 0.25)
        if writable:
            try:
                position += os.write(fd, data[position:position + 4096])
            except BlockingIOError:
                pass


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("name", help="destination basename under /var/tmp, starting with green1-")
    parser.add_argument("--port", type=Path, default=Path("/dev/ttyACM0"))
    args = parser.parse_args()
    if not re.fullmatch(r"green1-[A-Za-z0-9-]+\.img", args.name):
        parser.error("destination must be a green1-*.img basename")
    data = args.file.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    spec = importlib.util.spec_from_file_location("usb_serial_command", HELPER)
    assert spec is not None and spec.loader is not None
    usb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(usb)
    identity = usb.run(args.port, "cat /sys/class/block/mmcblk0/device/cid", 15)
    if CID.encode() not in [line.strip() for line in identity.replace(b"\r", b"").splitlines()]:
        raise RuntimeError("Connected USB shell is not Green1")

    receiver_path = "/var/tmp/green1-usb-receiver.py"
    receiver_digest = hashlib.sha256(RECEIVER.encode()).hexdigest()
    remote_check = usb.run(args.port, f"sha256sum {receiver_path} 2>/dev/null", 15)
    remote_lines = [line.strip() for line in remote_check.replace(b"\r", b"").splitlines()]
    if f"{receiver_digest}  {receiver_path}".encode() not in remote_lines:
        encoded = base64.b64encode(RECEIVER.encode()).decode()
        usb.run(args.port, ": >/var/tmp/green1-usb-receiver.b64", 15)
        for offset in range(0, len(encoded), 128):
            chunk = encoded[offset:offset + 128]
            usb.run(args.port, f"printf %s '{chunk}' >>/var/tmp/green1-usb-receiver.b64", 15)
        unpack = usb.run(args.port, f"base64 -d /var/tmp/green1-usb-receiver.b64 >{receiver_path}; sha256sum {receiver_path}", 20)
        unpack_lines = [line.strip() for line in unpack.replace(b"\r", b"").splitlines()]
        if f"{receiver_digest}  {receiver_path}".encode() not in unpack_lines:
            raise RuntimeError("Green1 receiver script did not match host source")

    nonce = secrets.token_hex(12)
    command = (
        f": >/var/tmp/green1-usb-receiver-stage.txt; "
        f"printf '\\nSTARTING:{nonce}\\n'; "
        f"python3 {receiver_path} {len(data)} {digest} {nonce} {args.name}\n"
    )
    fd = os.open(args.port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    original = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        fcntl.ioctl(fd, termios.TIOCMBIS, struct.pack("i", termios.TIOCM_DTR | termios.TIOCM_RTS))
        time.sleep(2)
        termios.tcflush(fd, termios.TCIFLUSH)
        send_all(fd, f"printf '\\nPING:{nonce}\\n'\n".encode(), time.monotonic() + 10)
        wait_for(fd, f"PING:{nonce}".encode(), time.monotonic() + 10)
        send_all(fd, command.encode(), time.monotonic() + 20)
        wait_for(fd, f"STARTING:{nonce}".encode(), time.monotonic() + 20)
        wait_for(fd, f"READY:{nonce}".encode(), time.monotonic() + 30, pulse=b"\x00")
        send_all(fd, b"\x02" + data, time.monotonic() + max(60, len(data) / 100000))
        done = wait_for(fd, f"DONE:{nonce}:".encode(), time.monotonic() + 60)
        if done != f"DONE:{nonce}:{digest}".encode():
            raise RuntimeError("Device reported a different SHA-256")
    finally:
        try:
            termios.tcsetattr(fd, termios.TCSANOW, original)
        except termios.error:
            pass
        os.close(fd)

    confirm = usb.run(args.port, f"sha256sum /var/tmp/{args.name}; wc -c /var/tmp/{args.name}", 20)
    lines = [line.strip() for line in confirm.replace(b"\r", b"").splitlines()]
    if f"{digest}  /var/tmp/{args.name}".encode() not in lines or f"{len(data)} /var/tmp/{args.name}".encode() not in lines:
        raise RuntimeError("Staged file failed independent device readback")
    print(f"Staged /var/tmp/{args.name}: {len(data)} bytes, SHA-256 {digest}")


if __name__ == "__main__":
    main()
