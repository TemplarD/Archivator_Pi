#!/usr/bin/env python3
"""Полный параллельный скан: время и результат против последовательного авто-поиска."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_auto import compress_best, decompress_best  # noqa: E402
from utils.piarc_parallel import compress_best as par_best  # noqa: E402

FILES = ["long_repeat.bin", "text_utf8.txt", "text_repeated.txt", "low_entropy.bin"]


def main():
    print("TF_KINDS:", end=" ")
    from utils import piarc_v6c as v6c
    print(v6c.TF_KINDS)
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:500_000]
    print(f"{'файл':20s} {'orig':>7s} {'посл.':>7s} {'t с':>6s} {'паралл.':>8s} "
          f"{'t с':>6s} {'Δ':>6s} {'%':>7s} {'конфиг':>34s} {'rt':>5s}")
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        t0 = time.time()
        b1, i1 = compress_best(data, pi)
        t1 = time.time() - t0
        t0 = time.time()
        b2, i2 = par_best(data, pi)
        t2 = time.time() - t0
        ok = decompress_best(b2, pi) == data
        print(f"{f:20s} {len(data):7d} {len(b1):7d} {t1:6.1f} {len(b2):8d} "
              f"{t2:6.1f} {len(b2)-len(b1):+6d} "
              f"{100*(len(data)-len(b2))/len(data):+7.2f} "
              f"{i2['const']+' '+i2['tf']+' D='+str(i2['D'])+' n='+str(i2['near']):>34s} "
              f"{str(ok):>5s}")
        print(f"{'':20s}   паралл-инфо: fmt={i2['fmt']} jobs={i2['jobs']}")


if __name__ == "__main__":
    main()
