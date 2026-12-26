#!/usr/bin/env python3
"""Алфавитные маски на БОЛЬШОМ словаре (локально): π hex 20M цифр против hex-подпоследовательностей.

Проверяем масштабирование: при D=20M hex-цифр ссылка стоит log2(D)+3 ≈ 27.3 бит,
матч 4 hex-символа = 4 байта файла (32 бита). Считаем покрытие и экономику с битмапом.
"""
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PI = ROOT / "data" / "pi_storage" / "pi_hex_100000000.txt"
N = 20_000_000


def h2(p):
    return 0.0 if p <= 0 or p >= 1 else -(p * math.log2(p) + (1 - p) * math.log2(1 - p))


def codes(buf: bytes, k: int) -> np.ndarray:
    a = np.frombuffer(buf, dtype=np.uint8).astype(np.uint64)
    m = len(a) - k + 1
    c = a[:m].copy()
    for j in range(1, k):
        c = (c << 8) | a[j:m + j]
    return c


def main():
    pi = PI.read_text().strip()[:N].encode()
    k = 4
    c = codes(pi, k)
    order = np.argsort(c, kind="stable")
    sc, sp = c[order], order.astype(np.int64)
    del c, order
    lg = math.log2(N)
    print(f"словарь: {N:,} hex-цифр, k={k}, ссылка ≈ {lg + 3:.1f} бит\n")
    alpha = set(b"0123456789abcdefABCDEF")
    for f in ("text_utf8.txt", "text_repeated.txt", "long_repeat.bin", "low_entropy.bin"):
        data = (ROOT / "test_compare" / f).read_bytes()
        n = len(data)
        sel = bytes((b | 0x20) if 65 <= b <= 70 else b for b in data if b in alpha)
        if len(sel) < 100:
            print(f"{f:20s} hex-символов мало ({len(sel)})")
            continue
        sub = sel
        dc = codes(sub, k)
        left = np.searchsorted(sc, dc, "left")
        right = np.searchsorted(sc, dc, "right")
        i = refs = cov = 0
        while i + k <= len(sub):
            a, b = int(left[i]), int(right[i])
            if b <= a:
                i += 1
                continue
            best_l, best_p = 0, -1
            for p in sp[a:min(b, a + 8)]:
                p = int(p)
                l = k
                while i + l < len(sub) and p + l < N and sub[i + l] == pi[p + l]:
                    l += 1
                if l > best_l:
                    best_l, best_p = l, p
            if 8 * best_l > lg + 3:
                refs += 1
                cov += best_l
                i += best_l
            else:
                i += 1
        p_share = len(sub) / n
        bm = n * h2(p_share) / 8
        gross = cov - refs * (lg + 3) / 8
        print(f"{f:20s} p={p_share:5.1%} подпосл={len(sub):6d} ссылок={refs:5d} "
              f"покрыто={cov:6d} gross={gross:+7.0f}Б битмап={bm:6.0f}Б "
              f"нетто={gross - bm:+7.0f}Б ({100*(gross - bm)/n:+.2f}% файла)")


if __name__ == "__main__":
    main()
