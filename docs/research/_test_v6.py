#!/usr/bin/env python3
"""PIARC v6: реальный roundtrip + замер π-gain на 5 тестовых файлах (hex-π 1M)."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_v6 import encode, decode  # noqa: E402

PI_HEX = (ROOT / "data" / "pi_storage" / "pi_hex_1000000.txt").read_text().strip()
FILES = ["text_utf8.txt", "random.bin", "low_entropy.bin",
         "text_repeated.txt", "long_repeat.bin"]


def main():
    print(f"hex-π: {len(PI_HEX)} цифр, C={len(PI_HEX).bit_length()/8:.2f} Б/ссылка\n")
    print(f"{'файл':22s} {'orig':>7s} {'архив':>7s} {'π-gain':>8s} {'ratio':>7s} "
          f"{'MATCH':>6s} {'сек':>6s}")
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        t0 = time.time()
        blob = encode(data, PI_HEX)
        back = decode(blob, PI_HEX)
        dt = time.time() - t0
        ok = back == data
        print(f"{f:22s} {len(data):7d} {len(blob):7d} {len(blob)-len(data):+8d} "
              f"{len(blob)/len(data):7.4f} {str(ok):>6s} {dt:6.1f}")
        if not ok:
            raise SystemExit("ROUNDTRIP FAILED")


if __name__ == "__main__":
    main()
