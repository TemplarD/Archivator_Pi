#!/usr/bin/env python3
"""PIARC v6 на 100M hex-цифр π (словарь с Kaggle) — замер против 1M."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

from utils.piarc_v6 import encode_refs, decode  # noqa: E402
from utils.piarc_v6_fast import find_refs_np, codes4, nibbles  # noqa: E402

FILES = ["text_utf8.txt", "random.bin", "low_entropy.bin",
         "text_repeated.txt", "long_repeat.bin"]


def main():
    t0 = time.time()
    pi = (ROOT / "data" / "pi_storage" / "pi_hex_100000000.txt").read_text().strip()
    print(f"π: {len(pi):,} hex-цифр, загрузка {time.time()-t0:.1f} с")
    t0 = time.time()
    codes = codes4(nibbles(pi))
    print(f"коды 4-граммов: {codes.size:,} ({time.time()-t0:.1f} с)\n")

    print(f"{'файл':20s} {'orig':>7s} {'ссылок':>7s} {'архив':>8s} {'π-gain':>8s} "
          f"{'ratio':>7s} {'MATCH':>6s} {'сек':>6s}")
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        t0 = time.time()
        refs = find_refs_np(data, pi, codes=codes, min_bytes=3)
        blob = encode_refs(data, pi, refs)
        back = decode(blob, pi)
        dt = time.time() - t0
        print(f"{f:20s} {len(data):7d} {len(refs):7d} {len(blob):8d} "
              f"{len(blob)-len(data):+8d} {len(blob)/len(data):7.4f} "
              f"{str(back == data):>6s} {dt:6.1f}")


if __name__ == "__main__":
    main()
