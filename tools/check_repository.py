#!/usr/bin/env python3
"""Check archived evidence copies and reproduce the hardware-tested resource."""

import csv
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
BOOT = ROOT / "boot/green1"
EMMC = BOOT / "emmc-access"
PHOTOS = ROOT / "hardware/photos/v5"
TESTED_RESOURCE_SHA256 = "efc98e1f422851558e987106766f62a9e157f6da11e0f1cfb94fd3543edcf82c"
TESTED_UIMAGE_SHA256 = "8b6be53d5eb40b6a7ad4f61f1002744706729c6c50d036df34986a0bfbed3b54"
TESTED_DTB_SHA256 = "ed9e21b807bd5dd17d4430ae18ef194635f7169cc0579ca776cc55e855c99f5d"
EMMC_RESOURCE_SHA256 = "1a640782c0c99ae74533819b9ddbf717d87797a7def7ec87e7af7a775bb70fec"
EMMC_UIMAGE_SHA256 = "d7c2ad400703c5b979c649f127aa55b3ac331927754a6554c285aa70a9ce63ab"
EMMC_ZIMAGE_SHA256 = "ae1c907dc082503d2fd3ae66733175453463ba79398593e3e3af81c848e3b1e1"
EMMC_DTB_SHA256 = "83322ed07c0319d6a847b01afe372d9b1400f485fee3b60471176d23ee3a9a33"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_photos() -> None:
    with (PHOTOS / "SHA256-MANIFEST.tsv").open(newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    assert len(rows) == 13
    for row in rows:
        data = (PHOTOS / row["file"]).read_bytes()
        assert len(data) == int(row["bytes"]), row["file"]
        assert digest(data) == row["sha256"], row["file"]


def check_boot_image() -> None:
    manifest = json.loads((BOOT / "green1-resource-stub-layout.json").read_text())
    image = (BOOT / "green1-resource-stub-4m.img").read_bytes()
    assert len(image) == 4 * 1024 * 1024
    assert digest(image) == manifest["resource_sha256"] == TESTED_RESOURCE_SHA256
    for name, entry in manifest["entries"].items():
        start = entry["resource_sector"] * 512
        data = image[start:start + entry["bytes"]]
        assert digest(data) == entry["sha256"], name
    assert digest((BOOT / "green1-linux-6.6.89.uImage").read_bytes()) == TESTED_UIMAGE_SHA256
    assert digest((BOOT / "factory-clock-win0-rotate1.dtb").read_bytes()) == TESTED_DTB_SHA256


def check_emmc_image() -> None:
    manifest = json.loads((EMMC / "green1-resource-stub-layout.json").read_text())
    image = (EMMC / "green1-resource-stub-4m.img").read_bytes()
    assert len(image) == 4 * 1024 * 1024
    assert digest(image) == manifest["resource_sha256"] == EMMC_RESOURCE_SHA256
    for name, entry in manifest["entries"].items():
        start = entry["resource_sector"] * 512
        data = image[start:start + entry["bytes"]]
        assert digest(data) == entry["sha256"], name
        assert entry["resource_sector"] + entry["sectors"] <= 8192, name
    uimage = (EMMC / "green1-linux-6.6.89.uImage").read_bytes()
    assert digest(uimage) == EMMC_UIMAGE_SHA256
    assert digest(uimage[64:]) == EMMC_ZIMAGE_SHA256
    magic, header_crc, _, size, _, _, data_crc, *_ = struct.unpack(">7I4B32s", uimage[:64])
    assert magic == 0x27051956 and size == len(uimage) - 64
    assert zlib.crc32(uimage[64:]) & 0xFFFFFFFF == data_crc
    assert zlib.crc32(uimage[:4] + bytes(4) + uimage[8:64]) & 0xFFFFFFFF == header_crc
    assert digest((EMMC / "factory-clock-win0-rotate1.dtb").read_bytes()) == EMMC_DTB_SHA256


def check_rebuild() -> None:
    inputs = (
        "build-green1-resource-stub.py", "uboot-resource-boot-stub.S", "factory-control.dtb",
        "resource-factory-only-4m.img", "green1-linux-6.6.89.uImage", "factory-clock-win0-rotate1.dtb",
    )
    outputs = (
        "green1-resource-stub-4m.img", "green1-resource-stub-layout.json",
        "green1-resource-stub.dtb", "uboot-resource-boot-stub.bin",
    )
    with tempfile.TemporaryDirectory(prefix="tigerbox-resource-check-") as directory:
        target = Path(directory)
        for name in inputs:
            shutil.copy2(BOOT / name, target / name)
        subprocess.run(["python3", str(target / "build-green1-resource-stub.py")], check=True, stdout=subprocess.DEVNULL)
        for name in outputs:
            assert (target / name).read_bytes() == (BOOT / name).read_bytes(), name


def check_emmc_rebuild() -> None:
    with tempfile.TemporaryDirectory(prefix="tigerbox-emmc-resource-check-") as directory:
        parent = Path(directory)
        target = parent / "emmc-access"
        target.mkdir()
        for name in ("uboot-resource-boot-stub.S", "factory-control.dtb", "resource-factory-only-4m.img"):
            shutil.copy2(BOOT / name, parent / name)
        for name in ("build-green1-resource-stub.py", "green1-linux-6.6.89.uImage", "factory-clock-win0-rotate1.dtb"):
            shutil.copy2(EMMC / name, target / name)
        subprocess.run(["python3", str(target / "build-green1-resource-stub.py")], check=True, stdout=subprocess.DEVNULL)
        for name in ("green1-resource-stub-4m.img", "green1-resource-stub-layout.json", "green1-resource-stub.dtb", "uboot-resource-boot-stub.bin", "uboot-resource-boot-stub-stage.bin"):
            assert (target / name).read_bytes() == (EMMC / name).read_bytes(), name


if __name__ == "__main__":
    check_photos()
    check_boot_image()
    check_emmc_image()
    check_rebuild()
    check_emmc_rebuild()
    print("Photo, both resource images, kernel, DTB, and rebuild checks passed")
