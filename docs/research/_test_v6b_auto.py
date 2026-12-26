#!/usr/bin/env python3
"""Авто-тюнинг v6b на всех тестовых файлах (D × XOR-ключи) + сравнение с v6."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_v6b import decode as dec_b  # noqa: E402
from utils.piarc_v6b_auto import auto_encode  # noqa: E402
from utils.piarc_v6 import encode as enc_hex, decode as dec_hex  # noqa: E402

FILES = ["text_utf8.txt", "text_repeated.txt", "long_repeat.bin",
         "random.bin", "low_entropy.bin"]


def main():
    pi_hex = (ROOT / "data" / "pi_storage" / "pi_hex_100000000.txt").read_text().strip()
    pi_bytes = bytes.fromhex(pi_hex[:4_000_000])        # 2M байт словаря
    print(f"словарь π: до {len(pi_bytes):,} байт\n")
    print(f"{'файл':20s} {'orig':>7s} {'v6 hex':>8s} {'v6b auto':>9s} {'%':>7s} "
          f"{'D':>9s} {'keys':>4s} {'MATCH':>6s} {'сек':>5s}")
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        a = enc_hex(data, pi_hex[:1_000_000])
        assert dec_hex(a, pi_hex[:1_000_000]) == data
        t0 = time.time()
        blob, info = auto_encode(data, pi_bytes)
        assert dec_b(blob, pi_bytes[:info["D_bytes"]]) == data
        print(f"{f:20s} {len(data):7d} {len(a):8d} {len(blob):9d} "
              f"{100*(len(data)-len(blob))/len(data):+7.2f} {info['D_bytes']:9,d} "
              f"{info['xor_keys']:4d} {'OK':>6s} {time.time()-t0:5.1f}")


if __name__ == "__main__":
    main()
