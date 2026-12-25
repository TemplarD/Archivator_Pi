#!/usr/bin/env python3
"""Направление 1: словарь из ШЕСТНАДЦАТЕРИЧНЫХ цифр π (полный алфавит 16).

Сравнение с текущим decimal-π (10 символов): снимает штраф (10/16)^L.
Генерируем hex-цифры π через gmpy2 (MPFR const_pi), кэшируем в data/pi_storage.
"""
import sys
import time
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

CACHE = ROOT / "data" / "pi_storage" / "pi_hex_1000000.txt"


def pi_hex(n):
    if CACHE.exists() and len(CACHE.read_text()) >= n:
        return CACHE.read_text()[:n]
    import gmpy2
    from gmpy2 import const_pi, floor, mpz
    gmpy2.get_context().precision = 4 * n + 128
    p = const_pi()
    v = floor((p - 3) * mpz(16) ** n)
    h = mpz(v).digits(16).rjust(n, '0')
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(h)
    return h


def build_index(pi, k=4):
    idx = defaultdict(list)
    for i in range(len(pi) - k + 1):
        idx[pi[i:i + k]].append(i)
    return idx


def greedy(data_hex, pi, idx, min_hex=4):
    n = len(data_hex)
    i = 0
    lens = []
    while i + 4 <= n:
        ps = idx.get(data_hex[i:i + 4])
        if not ps:
            i += 2
            continue
        best = 0
        for p in ps:
            l = 4
            while i + l < n and p + l < len(pi) and data_hex[i + l] == pi[p + l] and l < 32:
                l += 1
            if l > best:
                best = l
        best -= best % 2
        if best >= min_hex:
            lens.append(best)
            i += best
        else:
            i += 2
    return lens


def main():
    D = 1_000_000
    t0 = time.time()
    pi = pi_hex(D)
    print(f"hex-π: {len(pi)} digits, {time.time()-t0:.1f}s, head={pi[:32]}")
    idx = build_index(pi)
    C = math.log2(D) / 8
    print(f"ссылка стоит C = {C:.2f} B (энтропийно)\n")

    print(f"{'file':20s} {'orig':>7s} {'stretch':>8s} {'matched':>8s} "
          f"{'maxhex':>6s} {'saving':>8s}")
    for name in ["text_repeated.txt", "low_entropy.bin", "random.bin",
                 "long_repeat.bin", "text_utf8.txt"]:
        data = (ROOT / "test_compare" / name).read_bytes()
        dh = data.hex()
        lens = greedy(dh, pi, idx)
        matched = sum(lens) // 2
        save = sum(max(0.0, l / 2 - C) for l in lens)
        print(f"{name:20s} {len(data):7d} {len(lens):8d} {matched:8d} "
              f"{max(lens) if lens else 0:6d} {save:8.0f}B")


if __name__ == "__main__":
    main()
