#!/usr/bin/env python3
"""Свип параметров PIARC v6 (min_bytes, max_match_hex) на текстовых файлах."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from utils.piarc_v6 import encode, decode  # noqa: E402

PI = (ROOT / "data" / "pi_storage" / "pi_hex_1000000.txt").read_text().strip()


def main():
    files = ["text_utf8.txt", "text_repeated.txt", "low_entropy.bin"]
    print(f"{'файл':20s} {'min_b':>5s} {'maxhex':>6s} {'архив':>7s} {'π-gain':>7s} {'%':>6s}")
    for f in files:
        data = (ROOT / "test_compare" / f).read_bytes()
        for mb in (2, 3, 4):
            for mh in (32, 64, 128):
                blob = encode(data, PI, min_bytes=mb, max_match_hex=mh)
                back = decode(blob, PI)
                assert back == data, (f, mb, mh)
                print(f"{f:20s} {mb:5d} {mh:6d} {len(blob):7d} {len(blob)-len(data):+7d} "
                      f"{100*(len(data)-len(blob))/len(data):+6.2f}")


if __name__ == "__main__":
    main()
