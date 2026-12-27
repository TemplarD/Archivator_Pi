#!/usr/bin/env python3
"""Прунер в деле: полный авто-скан против (проводник top-k + фолбэк)."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_auto import decompress_best  # noqa: E402
from utils.piarc_parallel import compress_best  # noqa: E402

FILES = ["text_utf8.txt", "text_repeated.txt", "long_repeat.bin"]


def main():
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:500_000]
    print(f"{'файл':20s} {'полный скан':>12s} {'t с':>6s} {'прунер k=8':>11s} "
          f"{'t с':>6s} {'Δ Б':>6s} {'ускор.':>7s} {'jobs':>7s} {'rt':>5s}")
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        t0 = time.time()
        b1, i1 = compress_best(data, pi)
        t1 = time.time() - t0
        t0 = time.time()
        b2, i2 = compress_best(data, pi, prune_k=8)
        t2 = time.time() - t0
        ok = decompress_best(b2, pi) == data
        print(f"{f:20s} {len(b1):12d} {t1:6.1f} {len(b2):11d} {t2:6.1f} "
              f"{len(b2)-len(b1):+6d} {t1/max(t2,1e-9):6.1f}x {i2.get('jobs',0):7d} "
              f"{str(ok):>5s}")


if __name__ == "__main__":
    main()
