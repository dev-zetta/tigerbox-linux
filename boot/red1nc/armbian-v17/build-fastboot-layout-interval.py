#!/usr/bin/env python3
"""Build one bounded Loader write for Red1NC's Fastboot recovery layout."""

import hashlib
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
STOCK = ROOT / "tmp/red1nc/stock-first32m.img"
OUT = HERE / "red1nc-fastboot-layout-lba8128-8193.bin"
SECTOR = 512
START = 8128
COUNT = 66
STOCK_SHA = "ccbe8b9dc01061c586246453ad1aa87ff90f3b4b8c0294122fb61a62c88675c2"
STOCK_ENV_SHA = "831de6dcbee70e367d20a5641b93cc63bf4637c7b28585e7c8572712f43ae275"
STOCK_PARAMETER_SHA = "a9269a49ab0ce79ce68fa4278905cdb6aec0d89bab370e714fd208ca85cd34c5"
NEW_ENV_SHA = "cbaf360a432e262a1ee96bc39f0332c267b8774a8bf5dec03351d67cd9db7599"
NEW_PARAMETER_SHA = "ac18add013995f2f4e1ff2c1dde5325c6ec8abc59fdb6dca08e91accd23abea0"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    stock = STOCK.read_bytes()
    assert len(stock) == 32 * 1024 * 1024 and sha(stock) == STOCK_SHA
    assert sha(stock[8128 * SECTOR:8129 * SECTOR]) == STOCK_ENV_SHA
    assert sha(stock[8192 * SECTOR:8200 * SECTOR]) == STOCK_PARAMETER_SHA
    env = (HERE / "red1nc-fastboot-entry.env-sector-8128.bin").read_bytes()
    parameter = (HERE / "red1nc-armbian-parameter-2s.bin").read_bytes()
    assert len(env) == SECTOR and sha(env) == NEW_ENV_SHA
    assert len(parameter) == 2 * SECTOR and sha(parameter) == NEW_PARAMETER_SHA
    start = START * SECTOR
    original = stock[start:start + COUNT * SECTOR]
    result = bytearray(original)
    result[:SECTOR] = env
    result[64 * SECTOR:66 * SECTOR] = parameter
    assert len(result) == COUNT * SECTOR
    assert result[SECTOR:64 * SECTOR] == original[SECTOR:64 * SECTOR]
    assert OUT.parent == HERE and not OUT.exists()
    OUT.write_bytes(result)
    print(f"{OUT.name}: {len(result)} bytes; SHA-256 {sha(result)}; only LBA 8128 and 8192–8193 changed")


if __name__ == "__main__":
    main()
