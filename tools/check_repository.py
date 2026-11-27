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
ARMBIAN = BOOT / "armbian-v11"
ARMBIAN_V12 = BOOT / "armbian-v12"
ARMBIAN_V14 = BOOT / "armbian-v14"
ARMBIAN_V15 = BOOT / "armbian-v15-audio"
ARMBIAN_V16 = BOOT / "armbian-v16-audio"
ARMBIAN_V17 = BOOT / "armbian-v17-audio"
PHOTOS = ROOT / "hardware/photos/v5"
LED_PHOTO = ROOT / "hardware/photos/led-modules/15648.jpg"
LED_DAUGHTER_PHOTO = ROOT / "hardware/photos/led-modules/15649.jpg"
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
    led_photo = LED_PHOTO.read_bytes()
    assert len(led_photo) == 151421
    assert digest(led_photo) == "c3c5f547632bcc794dcb466eb62ab569b5547f5448976630b6bec44776ae1ee9"
    daughter_photo = LED_DAUGHTER_PHOTO.read_bytes()
    assert len(daughter_photo) == 102247
    assert digest(daughter_photo) == "8797c2d65b67e3296df6c2c0fc9290cb655e63cd77fd8b063363e8cfcf7d583c"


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


def check_armbian_image(armbian: Path, prefix: str, resource_hash: str, tail_hash: str) -> None:
    manifest = json.loads((armbian / f"{prefix}.json").read_text())
    resource = (armbian / f"{prefix}.resource-4m.img").read_bytes()
    tail = (armbian / f"{prefix}.tail-8m.img").read_bytes()
    patch = (armbian / f"{prefix}.patch-sector-512.bin").read_bytes()
    kernel = (armbian / "kernel-zImage").read_bytes()
    dtb = (armbian / "green1.dtb").read_bytes()
    old_resource = (EMMC / "green1-resource-stub-4m.img").read_bytes()
    assert manifest["target_emmc_cid"] == "15010038475446345206f710fe168895"
    assert len(resource) == len(old_resource) == 4 * 1024 * 1024
    assert len(tail) == 8 * 1024 * 1024 and len(patch) == 512
    assert digest(resource) == manifest["new_resource_sha256"] == resource_hash
    assert digest(tail) == manifest["tail_sha256"] == tail_hash
    assert digest(kernel) == manifest["kernel_zimage_sha256"]
    assert digest(dtb) == manifest["dtb_sha256"]
    assert digest(patch) == manifest["patch_sector_sha256"]
    assert manifest["patch_physical_lba"] == 24581
    assert resource[5 * 512:6 * 512] == patch
    assert resource[:5 * 512] == old_resource[:5 * 512]
    assert resource[6 * 512:] == old_resource[6 * 512:]
    uimage = tail[:manifest["kernel_sectors"] * 512]
    magic, header_crc, _, size, _, _, data_crc, *_ = struct.unpack(">7I4B32s", uimage[:64])
    assert magic == 0x27051956 and size == len(kernel)
    assert uimage[64:64 + size] == kernel
    assert zlib.crc32(uimage[64:64 + size]) & 0xFFFFFFFF == data_crc
    assert zlib.crc32(uimage[:4] + bytes(4) + uimage[8:64]) & 0xFFFFFFFF == header_crc
    dtb_offset = manifest["kernel_sectors"] * 512
    assert tail[dtb_offset:dtb_offset + len(dtb)] == dtb
    assert manifest["dtb_physical_lba"] == manifest["tail_physical_lba"] + manifest["kernel_sectors"]
    with tempfile.TemporaryDirectory(prefix="tigerbox-armbian-tail-check-") as directory:
        output = Path(directory) / prefix
        subprocess.run(["python3", str(EMMC / "build-armbian-tail.py"), str(armbian / "kernel-zImage"), str(armbian / "green1.dtb"), str(output)], check=True, stdout=subprocess.DEVNULL)
        for suffix in ("json", "resource-4m.img", "tail-8m.img", "patch-sector-512.bin"):
            assert output.with_suffix(f".{suffix}").read_bytes() == (armbian / f"{prefix}.{suffix}").read_bytes(), suffix


if __name__ == "__main__":
    check_photos()
    check_boot_image()
    check_emmc_image()
    check_rebuild()
    check_emmc_rebuild()
    check_armbian_image(ARMBIAN, "green1-armbian-v11-tail", "b6584c19b0b76be8974462af10c895b1d85a959d39cbd54ed081ce876d74b002", "32d3151084f25997d91070bda31ba02d7e7ca424cded57f69e224bd1c36b628b")
    check_armbian_image(ARMBIAN_V12, "green1-armbian-v12-led-tail", "5af5610f1aebd0995e998777762e7e7b036af19f7872bee743f6b9f549e93055", "535b0bfbd4b9d4e46a8b1647ce46533ea9333ef08df5deab462ddb089060efe3")
    check_armbian_image(ARMBIAN_V14, "green1-armbian-v14-sn3199", "d558708f46dbe6867e5637550cb15f7d47ee74c909fa913a8ee326288c48473b", "ccb6b0061723edc90a1ffc020a6d4d085342a061229d8aa1797eaab142bdbeb0")
    check_armbian_image(ARMBIAN_V15, "green1-armbian-v15-audio", "3029cbad67136250d14affac15cc761b156e81337ed27e65664edf3aca133645", "d9af27cdeee6c86f45c2ea3a57a07cff51b68ba1ff0d4e99f42b8d224b91a6b2")
    check_armbian_image(ARMBIAN_V16, "green1-armbian-v16-audio", "3029cbad67136250d14affac15cc761b156e81337ed27e65664edf3aca133645", "a7871dcc1dcb3f645b87c4552126f0aef6308e4eed8acc37d83cffa51d4115e5")
    check_armbian_image(ARMBIAN_V17, "green1-armbian-v17-audio", "3029cbad67136250d14affac15cc761b156e81337ed27e65664edf3aca133645", "64cb6071efa8349f0277f3dc7e51290c6a416183f628f1a3de062d34de5050ea")
    print("Photo, diagnostic resources, and Green1 Armbian v11/v12/v14/v15/v16/v17 image checks passed")
