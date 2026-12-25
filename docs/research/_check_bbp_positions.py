#!/usr/bin/env python3
"""Проверка BBP: доступ к цифрам π «с любой позиции» без вычисления предыдущих.

Сверяет bbp_hex_range(start, n) с кэшем hex-цифр π (pi_hex_1000000.txt)
и меряет время доступа.
"""
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "cpp_core" / "build"))

import pi_core  # noqa: E402

CACHE = ROOT / "data" / "pi_storage" / "pi_hex_1000000.txt"


def main():
    pi_hex = CACHE.read_text().strip()
    print(f"hex-π кэш: {len(pi_hex)} цифр, начало {pi_hex[:32]}")

    for pos in (0, 1000, 12_345, 100_000, 500_000, 999_000):
        t0 = time.time()
        got = pi_core.bbp_hex_range(pos, 16)
        dt = time.time() - t0
        exp = pi_hex[pos:pos + 16]
        print(f"pos={pos:7d}  {got}  {'OK' if got == exp else 'MISMATCH:' + exp}  {dt:.2f}s")

    # сколько стоит одна цифра (O(n) на цифру)
    for pos in (10_000, 100_000, 1_000_000):
        t0 = time.time()
        pi_core.bbp_hex_digit(pos)
        print(f"bbp_hex_digit({pos}) = {time.time()-t0:.2f}s")


if __name__ == "__main__":
    main()
