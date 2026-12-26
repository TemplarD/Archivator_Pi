#!/usr/bin/env python3
"""Финальный замер: auto-выбор с константами (v6b ∪ v6c × константы)."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_auto import compress_best, decompress_best  # noqa: E402

FILES = ["text_utf8.txt", "text_repeated.txt", "long_repeat.bin",
         "random.bin", "low_entropy.bin"]
PREV = {"text_utf8.txt": 11038, "text_repeated.txt": 8240,
        "long_repeat.bin": 15128, "random.bin": 8056, "low_entropy.bin": 102038}


def main():
    pi_hex = (ROOT / "data" / "pi_storage" / "pi_hex_100000000.txt").read_text().strip()
    pi_bytes = bytes.fromhex(pi_hex[:1_000_000])       # 500k байт π

    print(f"{'файл':18s} {'orig':>7s} {'было':>7s} {'стало':>7s} {'Δ':>6s} "
          f"{'%':>7s} {'конфиг':>34s} {'MATCH':>6s}")
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        t0 = time.time()
        blob, info = compress_best(data, pi_bytes, fast=len(data) > 50_000)
        back = decompress_best(blob, pi_bytes)
        cfg = (f"{info['fmt']} {info['const']} D={info['D']//1000}k "
               f"{info.get('tf', 'xor=' + str(info.get('xor_keys')))}"
               + (f" near={'D/8' if info.get('near', 0) and info['near'] < info['D'] else 'D'}"
                  if info['fmt'] == 'v6c' else ""))
        print(f"{f:18s} {len(data):7d} {PREV[f]:7d} {len(blob):7d} "
              f"{len(blob)-PREV[f]:+6d} {100*(len(data)-len(blob))/len(data):+7.2f} "
              f"{cfg:>34s} {str(back == data):>6s}  ({time.time()-t0:.0f} с)")


if __name__ == "__main__":
    main()
