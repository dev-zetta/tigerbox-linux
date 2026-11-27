#!/usr/bin/env python3
"""Render the device table from the CSV inventory and check it for drift."""

import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT / "devices/inventory.csv"
DOCUMENT = ROOT / "devices/README.md"
START = "<!-- DEVICE_TABLE_START -->"
END = "<!-- DEVICE_TABLE_END -->"
COLUMNS = (
    ("device_id", "Device"),
    ("nickname", "Nickname"),
    ("emmc_cid", "eMMC CID"),
    ("pcb_revision", "PCB revision"),
    ("soc", "SoC"),
    ("dram", "DRAM"),
    ("emmc_name", "eMMC marking/name"),
    ("lcd", "LCD"),
    ("wifi", "Wi-Fi"),
    ("baseline", "Baseline"),
    ("linux_6_6_ram", "Linux 6.6 RAM"),
    ("linux_6_6_cold", "Linux 6.6 cold eMMC"),
    ("latest_verified", "Last checked"),
    ("evidence", "Evidence"),
)


def cell(row: dict[str, str], key: str) -> str:
    value = row[key].strip()
    if key == "evidence" and value:
        return f"[record](../{value})"
    return value.replace("|", "\\|") or "—"


def table() -> str:
    with INVENTORY.open(newline="") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
    if not rows or any(None in row for row in rows):
        raise ValueError("Inventory is empty or has malformed rows")
    cids = [row["emmc_cid"] for row in rows if row["emmc_cid"]]
    if len(cids) != len(set(cids)):
        raise ValueError("Duplicate eMMC CID")
    lines = [
        "| " + " | ".join(label for _, label in COLUMNS) + " |",
        "| " + " | ".join("---" for _ in COLUMNS) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(cell(row, key) for key, _ in COLUMNS) + " |")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if README is stale")
    args = parser.parse_args()
    current = DOCUMENT.read_text()
    start = current.index(START) + len(START)
    end = current.index(END)
    updated = current[:start] + "\n" + table() + "\n" + current[end:]
    if args.check:
        if updated != current:
            parser.exit(1, "devices/README.md needs regeneration\n")
    else:
        DOCUMENT.write_text(updated)


if __name__ == "__main__":
    main()
