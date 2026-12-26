#!/usr/bin/env python3
"""Fuzzy-матчи при большом словаре: 4 байта с 1 отличающимся байтом (векторно).

Словарь: 50 МБ π (100M hex-цифр с Kaggle). Для всех 4-байтных окон данных сразу
перебираем варианты с 1 заменённым байтом (4×255) и проверяем в отсортированном
массиве 4-байтных кодов π. Экономика: цена ссылки = log2(D) + log2(1021) ≈ 36 бит
против 32 бит данных → проверяем, окупается ли вообще.
"""
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PI = ROOT / "data" / "pi_storage" / "pi_hex_100000000.txt"


def main():
    pi = bytes.fromhex(PI.read_text().strip()[:100_000_000])
    a = np.frombuffer(pi, dtype=np.uint8).astype(np.uint32)
    codes = (a[:-3] << 24) | (a[1:-2] << 16) | (a[2:-1] << 8) | a[3:]
    del a
    codes.sort()
    D = len(pi)
    cost = math.log2(D) + math.log2(4 * 255 + 1)
    print(f"словарь {D:,} байт; fuzzy-ссылка = {cost:.1f} бит ({cost/8:.2f} Б) "
          f"против 32 бит данных → выгода {32-cost:+.1f} бит\n")

    vals = np.arange(256, dtype=np.uint32)
    for name in ("text_utf8.txt", "text_repeated.txt", "long_repeat.bin"):
        data = (ROOT / "test_compare" / name).read_bytes()
        b = np.frombuffer(data, dtype=np.uint8).astype(np.uint32)
        n = len(data) - 3
        b0, b1, b2, b3 = b[:n], b[1:n + 1], b[2:n + 2], b[3:n + 3]
        base = (b0 << 24) | (b1 << 16) | (b2 << 8) | b3

        found = np.zeros(n, dtype=bool)
        for shift, cur in ((24, b0), (16, b1), (8, b2), (0, b3)):
            mask = np.uint32(~(0xFF << shift) & 0xFFFFFFFF)
            vs = (base & mask)[:, None] | (vals[None, :] << shift)   # (n, 256)
            vs = np.where(cur[:, None] == vals[None, :], np.uint32(0), vs)
            flat = vs.ravel()
            idx = np.searchsorted(codes, flat)
            idx = np.minimum(idx, codes.size - 1)
            ok = (codes[idx] == flat) & (flat != 0)
            found |= ok.reshape(n, 256).any(axis=1)
        print(f"{name:20s} окон={n:6d} с fuzzy-матчем={int(found.sum()):6d} "
              f"({100*found.mean():5.1f} %)  → цена ссылки 36 бит vs 32 бит данных")


if __name__ == "__main__":
    main()
