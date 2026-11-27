#!/usr/bin/env python3
"""Set Green1's clock from the host over its development USB console."""

import argparse
import importlib.util
from pathlib import Path
import time


CID = "15010038475446345206f710fe168895"
HELPER = Path(__file__).resolve().parents[1] / "boot/green1/emmc-access/usb-serial-command.py"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=Path, default=Path("/dev/ttyACM0"))
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("usb_serial_command", HELPER)
    assert spec is not None and spec.loader is not None
    usb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(usb)

    epoch = int(time.time())
    command = (
        f'if [ "$(cat /sys/class/block/mmcblk0/device/cid)" = {CID} ]; then '
        f'date -u -s "@{epoch}" >/dev/null && fake-hwclock save && '
        'printf "GREEN1_EPOCH=%s\\n" "$(date -u +%s)"; '
        'else printf "GREEN1_WRONG_DEVICE\\n"; fi'
    )
    output = usb.run(args.port, command, 20)
    lines = [line.strip() for line in output.replace(b"\r", b"").splitlines()]
    matches = [line for line in lines if line.startswith(b"GREEN1_EPOCH=")]
    if len(matches) != 1:
        raise RuntimeError("Green1 clock update was not confirmed")
    device_epoch = int(matches[0].split(b"=", 1)[1])
    skew = abs(device_epoch - time.time())
    if skew > 10:
        raise RuntimeError(f"Green1 clock remains {skew:.1f} seconds from host time")
    print(f"Green1 clock set from host, approximate transport skew {skew:.1f}s; fake-hwclock saved")


if __name__ == "__main__":
    main()
