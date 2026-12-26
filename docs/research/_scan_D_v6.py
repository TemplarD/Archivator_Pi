#!/usr/bin/env python3
"""Скан D (размера hex-π словаря): где оптимум π-gain для PIARC v6."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

from utils.piarc_v6 import encode_refs, decode  # noqa: E402
from utils.piarc_v6_fast import find_refs_np, codes4, nibbles  # noqa: E402

DS = [1_000_000, 2_000_000, 4_000_000, 8_000_000,
      16_000_000, 32_000_000, 100_000_000]


def main():
    pi = (ROOT / "data" / "pi_storage" / "pi_hex_100000000.txt").read_text().strip()
    codes_full = codes4(nibbles(pi))
    print(f"π: {len(pi):,} hex-цифр\n")
    print(f"{'файл':18s} {'D':>11s} {'ссылок':>7s} {'архив':>8s} {'π-gain':>8s} "
          f"{'ratio':>7s} {'%':>7s}")
    for f in ("text_utf8.txt", "low_entropy.bin"):
        data = (ROOT / "test_compare" / f).read_bytes()
        best = None
        for D in DS:
            pih = pi[:D]
            c = codes_full[:D - 3]
            refs = find_refs_np(data, pih, codes=c, min_bytes=3)
            blob = encode_refs(data, pih, refs)
            assert decode(blob, pih) == data
            gain = len(blob) - len(data)
            print(f"{f:18s} {D:11,d} {len(refs):7d} {len(blob):8d} {gain:+8d} "
                  f"{len(blob)/len(data):7.4f} {100*(len(data)-len(blob))/len(data):+7.2f}")
            if best is None or gain < best[1]:
                best = (D, gain)
        print(f"  → лучший D={best[0]:,} (π-gain {best[1]:+d})\n")


if __name__ == "__main__":
    main()
