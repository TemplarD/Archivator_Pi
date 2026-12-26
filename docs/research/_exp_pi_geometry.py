#!/usr/bin/env python3
"""Геометрия/многомерность π: есть ли структура, которую можно использовать.

Считаем на 100M hex-цифр π:
  • chi²/dof для k-граммов (k=1..5) — многомерная равномерность;
  • энтропию H(k) и условную энтропию H(digit | предыдущие k-1) — есть ли
    сжимаемость у самих цифр π;
  • автокорреляцию значений цифр на лагах 1..32;
  • взаимную информацию соседних цифр.
"""
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PI_FILE = ROOT / "data" / "pi_storage" / "pi_hex_100000000.txt"


def entropy_from_counts(cnt):
    tot = cnt.sum()
    p = cnt[cnt > 0] / tot
    return float(-(p * np.log2(p)).sum())


def kgram(codes, k):
    n = len(codes) - k + 1
    c = codes[:n].astype(np.uint32).copy()
    for j in range(1, k):
        c = c * 16 + codes[j:j + n]
    return c


def main():
    lut = np.zeros(256, dtype=np.uint8)
    for i, ch in enumerate(b"0123456789abcdef"):
        lut[ch] = i
    s = PI_FILE.read_text().strip()
    nib = lut[np.frombuffer(s.encode(), dtype=np.uint8)]
    N = len(nib)
    print(f"π: {N:,} hex-цифр\n")

    print("=== многомерная равномерность (chi²/dof) ===")
    codes = nib.astype(np.uint32)
    for k in (1, 2, 3, 4, 5):
        c = codes if k == 1 else kgram(codes, k)
        bins = 16 ** k
        cnt = np.bincount(c, minlength=bins)
        exp = cnt.sum() / bins
        chi = float(((cnt - exp) ** 2 / exp).sum())
        dof = bins - 1
        H = entropy_from_counts(cnt)
        print(f"k={k}: bins={bins:9,d} chi²/dof={chi/dof:7.4f}  H={H:7.4f} бит "
              f"(макс {4*k})  сжатие={4*k - H:+.4f} бит/{k} цифр")
        del c, cnt

    print("\n=== условная энтропия H(цифра | k-1 предыдущих) ===")
    for k in (2, 3, 4):
        cnt = np.bincount(kgram(codes, k), minlength=16 ** k)
        H = entropy_from_counts(cnt)
        print(f"k={k}: H={H:7.4f} → на цифру {H/k:7.4f} бит (максимум 4.0)")
        del cnt

    print("\n=== автокорреляция значений цифр (первые 10M) ===")
    x = nib[:10_000_000].astype(np.float32)
    mu = x.mean()
    var = ((x - mu) ** 2).mean()
    for lag in (1, 2, 3, 4, 8, 16, 32, 64):
        cov = ((x[:-lag] - mu) * (x[lag:] - mu)).mean()
        print(f"lag={lag:3d}: r={cov/var:+.6f}")

    print("\n=== взаимная информация соседних цифр ===")
    a = nib[:10_000_000].astype(np.uint32)
    p2 = np.bincount((a[:-1] << 4) | a[1:], minlength=256)
    p2 = p2 / p2.sum()
    marg = p2.reshape(16, 16).sum(axis=1)
    H2 = float(-(p2[p2 > 0] * np.log2(p2[p2 > 0])).sum())
    H1 = float(-(marg[marg > 0] * np.log2(marg[marg > 0])).sum())
    mi = 2 * H1 - H2
    print(f"H(1)={H1:.4f}  H(2)={H2:.4f}  MI={mi:+.6f} бит/пара (0 = независимость)")

    print("\n=== оценка «геометрической» размерности облака точек ===")
    pts = np.stack([nib[:1_000_000].astype(np.float64),
                    nib[1:1_000_001].astype(np.float64)], axis=1) / 16.0
    for scale in (16, 32, 64):
        occ = len({(int(y * scale), int(x * scale)) for x, y in pts[:200_000]})
        print(f"сетка {scale}×{scale}: занято {occ} из {scale*scale} "
              f"({100*occ/(scale*scale):.1f}%)")


if __name__ == "__main__":
    sys.exit(main())
