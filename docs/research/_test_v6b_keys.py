#!/usr/bin/env python3
"""Сколько XOR-ключей пробовать (16 / 64 / 256) + авто-выбор D."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_v6b import encode as enc_b, decode as dec_b  # noqa: E402

PI_HEX = (ROOT / "data" / "pi_storage" / "pi_hex_100000000.txt").read_text().strip()
FILES = ["text_utf8.txt", "text_repeated.txt", "long_repeat.bin"]


def main():
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        line = [f"{f:20s} orig={len(data):6d}"]
        for D_hex in (500_000, 1_000_000):
            pi = bytes.fromhex(PI_HEX[:D_hex])
            for keys in (1, 16, 64, 256):
                t0 = time.time()
                blob = enc_b(data, pi, xor_keys=keys)
                assert dec_b(blob, pi) == data
                line.append(f"D{D_hex//1000}k/x{keys}={len(blob)} "
                            f"({100*(len(data)-len(blob))/len(data):+.2f}%,{time.time()-t0:.1f}s)")
        print("\n  ".join(line))


if __name__ == "__main__":
    main()
