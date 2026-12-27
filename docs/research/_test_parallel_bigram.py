#!/usr/bin/env python3
"""Финальный авто-поиск с биграммами (v6d + k=2/3), параллельный скан."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_auto import decompress_best  # noqa: E402
from utils.piarc_parallel import compress_best as par_best  # noqa: E402

FILES = ["long_repeat.bin", "text_utf8.txt", "text_repeated.txt",
         "low_entropy.bin", "random.bin"]


def main():
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:500_000]
    print(f"{'файл':20s} {'orig':>7s} {'архив':>7s} {'%':>7s} {'t с':>6s} "
          f"{'fmt':>5s} {'конфиг':>28s} {'rt':>5s}")
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        t0 = time.time()
        blob, info = par_best(data, pi)
        dt = time.time() - t0
        ok = decompress_best(blob, pi) == data
        cfg = f"{info['const']} {info.get('tf', info.get('xor_keys'))} D={info['D']} n={info.get('near')}"
        print(f"{f:20s} {len(data):7d} {len(blob):7d} "
              f"{100*(len(data)-len(blob))/len(data):+7.2f} {dt:6.1f} "
              f"{info['fmt']:>5s} {cfg:>28s} {str(ok):>5s}")


if __name__ == "__main__":
    main()
