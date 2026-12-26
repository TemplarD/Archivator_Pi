#!/usr/bin/env python3
"""Где π-слой может дать плюс: большие НЕсжимаемые данные.

Гипотеза: на случайных данных матчи 3 байта встречаются с вероятностью
D/2^24; при больших файлах суммарная экономия может перекрыть заголовок.
Проверяем на random 1 МБ и 4 МБ, а также на уже сжатом (gz) файле.
"""
import gzip
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from utils.piarc_v6b import encode as enc_b, decode as dec_b  # noqa: E402


def main():
    pi_hex = (ROOT / "data" / "pi_storage" / "pi_hex_100000000.txt").read_text().strip()
    pi_all = bytes.fromhex(pi_hex[:1_000_000])

    cases = {}
    rnd = os.urandom(1 << 20)
    cases["random_1MB"] = rnd
    cases["random_4MB"] = os.urandom(4 << 20)
    cases["gzip_of_text"] = gzip.compress((ROOT / "test_compare/text_utf8.txt").read_bytes())

    print(f"{'данные':16s} {'orig':>9s} {'D=125k':>9s} {'D=250k':>9s} {'D=500k':>9s} "
          f"{'лучший vs orig':>15s}")
    for name, data in cases.items():
        row = []
        best = None
        for D in (125_000,250_000,500_000):
            blob = enc_b(data, pi_all[:D], xor_keys=1)
            assert dec_b(blob, pi_all[:D]) == data
            row.append(f"{len(blob):9d}")
            if best is None or len(blob) < best:
                best = len(blob)
        print(f"{name:16s} {len(data):9d} " + " ".join(row) +
              f" {best-len(data):+9d} ({100*(len(data)-best)/len(data):+.3f} %)")


if __name__ == "__main__":
    main()
