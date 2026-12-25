#!/usr/bin/env python3
"""Сравнение: decimal-π vs hex-π, скан размера словаря D (направления 1 и 3).

Считаем «теоретическую экономию» = Σ max(0, b - C), C = log2(D)/8,
для реального greedy-поиска по обоим словарям.
"""
import sys, math, time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from compression.pi_cpp_accelerator import CPPAccelerator

FILES = ["text_repeated.txt", "low_entropy.bin", "random.bin",
         "long_repeat.bin", "text_utf8.txt"]


def pi_hex(n):
    import gmpy2
    from gmpy2 import const_pi, floor, mpz
    gmpy2.get_context().precision = 4 * n + 128
    return mpz(floor((const_pi() - 3) * mpz(16) ** n)).digits(16).rjust(n, '0')


def build_index(pi, k=4):
    idx = defaultdict(list)
    for i in range(len(pi) - k + 1):
        idx[pi[i:i + k]].append(i)
    return idx


def greedy_saving(dh, pi, idx, C):
    n = len(dh); i = 0; saving = 0.0; cnt = 0; maxl = 0; matched = 0
    while i + 4 <= n:
        ps = idx.get(dh[i:i + 4])
        if not ps:
            i += 2; continue
        best = 0
        for p in ps:
            l = 4
            while i + l < n and p + l < len(pi) and dh[i + l] == pi[p + l] and l < 32:
                l += 1
            if l > best: best = l
        best -= best % 2
        if best >= 4:
            cnt += 1; matched += best // 2
            if best // 2 > C:
                saving += best / 2 - C
            maxl = max(maxl, best)
            i += best
        else:
            i += 2
    return saving, cnt, matched, maxl


def main():
    acc = CPPAccelerator(use_cpp=True)
    dec_pi = acc.generate_pi(1_000_000, num_workers=39)

    rows = []
    for label, pi in [("decimal-π 1M", dec_pi[:1_000_000]),
                      ("hex-π 1M", pi_hex(1_000_000))]:
        t0 = time.time()
        idx = build_index(pi)
        C = math.log2(len(pi)) / 8
        print(f"\n=== {label}  (D={len(pi)}, C={C:.2f} B, index {time.time()-t0:.1f}s)")
        print(f"{'file':20s} {'orig':>7s} {'stretch':>8s} {'matched':>8s} "
              f"{'maxhex':>6s} {'saving':>8s} {'%':>6s}")
        for name in FILES:
            data = (ROOT / "test_compare" / name).read_bytes()
            dh = data.hex()
            s, cnt, matched, ml = greedy_saving(dh, pi, idx, C)
            rows.append((label, name, len(data), cnt, matched, ml, s))
            print(f"{name:20s} {len(data):7d} {cnt:8d} {matched:8d} "
                  f"{ml:6d} {s:8.0f}B {100*s/len(data):5.2f}%")

    # скан D для hex-π
    print("\n=== Скан D (hex-π, файл text_utf8.txt 12 KB + random.bin 8 KB)")
    for D in (250_000, 500_000, 1_000_000, 2_000_000):
        t0 = time.time()
        pi = pi_hex(D)
        idx = build_index(pi)
        C = math.log2(D) / 8
        out = []
        for name in ("text_utf8.txt", "random.bin", "low_entropy.bin"):
            data = (ROOT / "test_compare" / name).read_bytes()
            s, cnt, matched, ml = greedy_saving(data.hex(), pi, idx, C)
            out.append(f"{name.split('.')[0]}:{100*s/len(data):.2f}%")
        print(f"  D={D:9d} C={C:.2f}B  " + "  ".join(out) + f"  ({time.time()-t0:.1f}s)")


if __name__ == "__main__":
    main()
