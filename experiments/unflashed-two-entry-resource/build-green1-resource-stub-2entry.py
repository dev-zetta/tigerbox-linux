#!/usr/bin/env python3
"""Package a factory-shape, two-entry resource with raw Linux payloads."""

from pathlib import Path
import hashlib
import json
import struct
import subprocess

HERE = Path(__file__).resolve().parent
SECTOR = 512
RESOURCE_PHYSICAL_LBA = 24576
UBOOT_LBA_BIAS = 8192
RESOURCE_LOGICAL_LBA = RESOURCE_PHYSICAL_LBA - UBOOT_LBA_BIAS
RESOURCE_SECTORS = 8192


def align(value: int, to: int) -> int:
    return (value + to - 1) // to * to


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def be32(value: int) -> bytes:
    return struct.pack(">I", value)


def insert_chosen_property(dtb: bytes, name: bytes, value: bytes) -> bytes:
    header = list(struct.unpack_from(">10I", dtb))
    assert header[0] == 0xD00DFEED and header[1] == len(dtb)
    struct_start, strings_start = header[2], header[3]
    strings_size, struct_size = header[8], header[9]
    pos = struct_start
    names: list[bytes] = []
    insert_at = None
    while pos < struct_start + struct_size:
        token_at = pos
        token = struct.unpack_from(">I", dtb, pos)[0]
        pos += 4
        if token == 1:
            end = dtb.index(0, pos)
            names.append(dtb[pos:end])
            pos = align(end + 1, 4)
        elif token == 2:
            if names == [b"", b"chosen"]:
                insert_at = token_at
                break
            names.pop()
        elif token == 3:
            length = struct.unpack_from(">I", dtb, pos)[0]
            pos += 8 + align(length, 4)
        elif token == 4:
            continue
        elif token == 9:
            break
        else:
            raise ValueError(f"Unexpected FDT token {token} at {token_at:x}")
    assert insert_at is not None
    prop = be32(3) + be32(len(value)) + be32(strings_size) + value
    prop += bytes(align(len(prop), 4) - len(prop))
    old_strings_end = strings_start + strings_size
    result = dtb[:insert_at] + prop + dtb[insert_at:old_strings_end] + name + b"\0" + dtb[old_strings_end:]
    header[1] = len(result)
    header[3] += len(prop)
    header[8] += len(name) + 1
    header[9] += len(prop)
    result = struct.pack(">10I", *header) + result[40:]
    assert len(result) == header[1]
    return result


def resource_entry(path: bytes, offset_sectors: int, size: int) -> bytes:
    assert len(path) < 256
    entry = b"ENTR" + path + bytes(256 - len(path)) + struct.pack("<II", offset_sectors, size)
    return entry + bytes(SECTOR - len(entry))


def build_resource(dtb: bytes, logo: bytes, uimage: bytes, linux_dtb: bytes) -> tuple[bytes, dict]:
    contents = [
        (b"rk-kernel.dtb", dtb),
        (b"logo.bmp", logo),
        (b"green1-kernel.uImage", uimage),
        (b"green1-linux.dtb", linux_dtb),
    ]
    indexed = contents[:2]
    offset = 1 + len(indexed)
    entries = []
    layout = {}
    for index, (name, data) in enumerate(contents):
        if index < len(indexed):
            entries.append(resource_entry(name, offset, len(data)))
        layout[name.decode()] = {
            "resource_sector": offset,
            "physical_lba": RESOURCE_PHYSICAL_LBA + offset,
            "uboot_logical_lba": RESOURCE_LOGICAL_LBA + offset,
            "bytes": len(data),
            "sectors": align(len(data), SECTOR) // SECTOR,
            "sha256": sha256(data),
        }
        offset += align(len(data), SECTOR) // SECTOR
    assert offset <= RESOURCE_SECTORS, (offset, RESOURCE_SECTORS)
    header = b"RSCE" + struct.pack("<HHBBBxI", 0, 0, 1, 1, 1, len(indexed))
    assert len(header) == 16
    image = bytearray(RESOURCE_SECTORS * SECTOR)
    image[:len(header)] = header
    for i, entry in enumerate(entries):
        image[(1 + i) * SECTOR:(2 + i) * SECTOR] = entry
    for name, data in contents:
        start = layout[name.decode()]["resource_sector"] * SECTOR
        image[start:start + len(data)] = data
    return bytes(image), layout


def assemble(kernel_lba: int, dtb_lba: int, kernel_sectors: int, dtb_sectors: int) -> bytes:
    source = HERE / "uboot-resource-boot-stub.S"
    obj = HERE / "uboot-resource-boot-stub-2entry.o"
    raw = HERE / "uboot-resource-boot-stub-2entry.bin"
    subprocess.run(
        [
            "arm-none-eabi-as", "-mcpu=cortex-a7",
            f"--defsym=KERNEL_LBA={kernel_lba}",
            f"--defsym=DTB_LBA={dtb_lba}",
            f"--defsym=KERNEL_SECTORS={kernel_sectors}",
            f"--defsym=DTB_SECTORS={dtb_sectors}",
            "-o", str(obj), str(source),
        ],
        check=True,
    )
    subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", str(obj), str(raw)], check=True)
    return raw.read_bytes()


factory = (HERE / "factory-control.dtb").read_bytes()
factory_resource = (HERE / "resource-factory-only-4m.img").read_bytes()
entry = factory_resource[2 * SECTOR:3 * SECTOR]
assert entry[:4] == b"ENTR" and entry[4:12] == b"logo.bmp"
logo_offset, logo_size = struct.unpack_from("<II", entry, 260)
logo = factory_resource[logo_offset * SECTOR:logo_offset * SECTOR + logo_size]
uimage = (HERE / "green1-linux-6.6.89.uImage").read_bytes()
linux_dtb = (HERE / "factory-clock-win0-rotate1.dtb").read_bytes()
kernel_sectors = align(len(uimage), SECTOR) // SECTOR
dtb_sectors = align(len(linux_dtb), SECTOR) // SECTOR

stub = assemble(0, 0, kernel_sectors, dtb_sectors)
embedded_dtb = insert_chosen_property(factory, b"tigerbox,stage", stub)
_, first_layout = build_resource(embedded_dtb, logo, uimage, linux_dtb)
stub = assemble(
    first_layout["green1-kernel.uImage"]["uboot_logical_lba"],
    first_layout["green1-linux.dtb"]["uboot_logical_lba"],
    kernel_sectors,
    dtb_sectors,
)
final_dtb = insert_chosen_property(factory, b"tigerbox,stage", stub)
assert len(final_dtb) == len(embedded_dtb)
resource, layout = build_resource(final_dtb, logo, uimage, linux_dtb)
assert layout["green1-kernel.uImage"]["uboot_logical_lba"] == first_layout["green1-kernel.uImage"]["uboot_logical_lba"]
assert layout["green1-linux.dtb"]["uboot_logical_lba"] == first_layout["green1-linux.dtb"]["uboot_logical_lba"]
assert len(stub) < 4096
(HERE / "uboot-resource-boot-stub-2entry-stage.bin").write_bytes(stub + bytes(4096 - len(stub)))
(HERE / "green1-resource-stub-2entry.dtb").write_bytes(final_dtb)
(HERE / "green1-resource-stub-2entry-4m.img").write_bytes(resource)
manifest = {"resource_physical_lba": RESOURCE_PHYSICAL_LBA, "uboot_lba_bias": UBOOT_LBA_BIAS, "indexed_entries": 2, "stub_bytes": len(stub), "stub_sha256": sha256(stub), "resource_sha256": sha256(resource), "entries": layout}
(HERE / "green1-resource-stub-2entry-layout.json").write_text(json.dumps(manifest, indent=2) + "\n")
print(json.dumps(manifest, indent=2))
