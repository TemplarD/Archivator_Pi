#!/usr/bin/env python3
"""Эксперимент: циклическое π-архивирование (v6^n), зстд после v6, XOR-ключ.

Идея пользователя: если π-архив можно снова прогнать через π-кодирование
много раз — сжимается ли он дальше? Проверяем реальными размерами на диске.
"""
import sys
import zstandard as zstd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_v6 import encode, decode  # noqa: E402

PI = (ROOT / "data" / "pi_storage" / "pi_hex_1000000.txt").read_text().strip()
ZC = zstd.ZstdCompressor(level=19)


def zstd(data):
    return ZC.compress(data)


def main():
    files = ["text_utf8.txt", "text_repeated.txt", "low_entropy.bin", "random.bin"]
    print("=== A. Циклы v6: v6(v6(...(data))) ===")
    print(f"{'файл':20s} {'orig':>7s} {'v6^1':>7s} {'v6^2':>7s} {'v6^3':>7s} "
          f"{'v6^4':>7s} {'v6^5':>7s}")
    for f in files:
        data = (ROOT / "test_compare" / f).read_bytes()
        cur = data
        sizes = []
        for k in range(5):
            cur = encode(cur, PI)
            # проверяем, что архив остаётся декодируемым
            assert decode(cur, PI) == (data if k == 0 else prev), (f, k)
            prev = cur
            sizes.append(len(cur))
        print(f"{f:20s} {len(data):7d} " + " ".join(f"{s:7d}" for s in sizes))

    print("\n=== B. Комбинация с zstd-19 ===")
    print(f"{'файл':20s} {'orig':>7s} {'zstd':>7s} {'v6':>7s} {'v6→zstd':>8s} "
          f"{'zstd→v6':>8s} {'v6→zstd→v6':>10s}")
    for f in files:
        data = (ROOT / "test_compare" / f).read_bytes()
        a = encode(data, PI)
        b = zstd(data)
        c = zstd(a)
        d = encode(b, PI)
        e = encode(c, PI)
        assert decode(a, PI) == data
        assert decode(d, PI) == b
        assert decode(e, PI) == c
        print(f"{f:20s} {len(data):7d} {len(b):7d} {len(a):7d} {len(c):8d} "
              f"{len(d):8d} {len(e):10d}")

    print("\n=== C. XOR-ключ: выбор лучшего из 16 (оптимизация «под π») ===")
    for f in files[:2]:
        data = (ROOT / "test_compare" / f).read_bytes()
        sizes = {}
        for key in range(16):
            x = bytes(b ^ key for b in data)
            sizes[key] = len(encode(x, PI))
        best = min(sizes, key=sizes.get)
        worst = max(sizes, key=sizes.get)
        avg = sum(sizes.values()) / len(sizes)
        print(f"{f:20s} orig={len(data)} среднее={avg:.0f} лучший={sizes[best]} "
              f"(key={best}) худший={sizes[worst]} (key={worst})")


if __name__ == "__main__":
    main()
