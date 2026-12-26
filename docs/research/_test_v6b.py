#!/usr/bin/env python3
"""v6 (hex) vs v6b (байтовый словарь + XOR-ключ) на тестовых файлах."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_v6 import encode as enc_hex, decode as dec_hex  # noqa: E402
from utils.piarc_v6b import encode as enc_b, decode as dec_b  # noqa: E402

PI_HEX = (ROOT / "data" / "pi_storage" / "pi_hex_1000000.txt").read_text().strip()
PI_BYTES = bytes.fromhex(PI_HEX)
FILES = ["text_utf8.txt", "text_repeated.txt", "random.bin",
         "low_entropy.bin", "long_repeat.bin"]


def main():
    print(f"π: {len(PI_HEX)} hex-цифр = {len(PI_BYTES)} байт")
    print(f"{'файл':20s} {'orig':>7s} {'v6 hex':>8s} {'v6b байт':>9s} "
          f"{'v6b+xor16':>10s} {'лучший %':>9s}")
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        a = enc_hex(data, PI_HEX)
        assert dec_hex(a, PI_HEX) == data
        b = enc_b(data, PI_BYTES, xor_keys=1)
        assert dec_b(b, PI_BYTES) == data
        c = enc_b(data, PI_BYTES, xor_keys=16)
        assert dec_b(c, PI_BYTES) == data
        best = min(len(a), len(b), len(c))
        print(f"{f:20s} {len(data):7d} {len(a):8d} {len(b):9d} {len(c):10d} "
              f"{100*(len(data)-best)/len(data):+8.2f}%")


if __name__ == "__main__":
    t0 = time.time()
    main()
    print(f"\nвсего {time.time()-t0:.1f} с")
