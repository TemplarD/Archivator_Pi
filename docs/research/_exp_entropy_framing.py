#!/usr/bin/env python3
"""Оценка: сколько даст энтропийное кодирование обрамления (gap + length).

Берём π-hex словарь, отбираем ссылки b >= 3 байта, считаем:
  • n_refs, matched, raw bytes
  • Shannon-энтропию потоков gap и length
  • оценку размера архива: raw + n*(log2(D)/8) + (H_gap + H_len)*n/8
"""
import sys, math
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))


def pi_hex(n):
    import gmpy2
    from gmpy2 import const_pi, floor, mpz
    gmpy2.get_context().precision = 4 * n + 256
    return mpz(floor((const_pi() - 3) * mpz(16) ** n)).digits(16).rjust(n, '0')


def entropy(counter):
    tot = sum(counter.values())
    if not tot:
        return 0.0
    return -sum(c / tot * math.log2(c / tot) for c in counter.values() if c)


def collect(data, pi, idx, min_b):
    dh = data.hex()
    n = len(dh)
    refs, gaps = [], []
    pos = 0
    i = 0
    while i + 4 <= n:
        ps = idx.get(dh[i:i + 4])
        best = 0
        if ps:
            for p in ps:
                l = 4
                while i + l < n and p + l < len(pi) and dh[i + l] == pi[p + l] and l < 32:
                    l += 1
                if l > best:
                    best = l
        best -= best % 2
        b = best // 2
        if b >= min_b:
            refs.append(b)
            gaps.append(i // 2 - pos)
            pos = i // 2 + b
            i += best
        else:
            i += 2
    gaps.append(len(data) - pos)
    return refs, gaps


def main():
    files = ["text_utf8.txt", "random.bin", "low_entropy.bin",
             "text_repeated.txt", "long_repeat.bin"]
    for D in (1_000_000, 2_000_000):
        pi = pi_hex(D)
        idx = defaultdict(list)
        for i in range(len(pi) - 3):
            idx[pi[i:i + 4]].append(i)
        C = math.log2(D) / 8
        print(f"\n=== hex-π D={D:,}  C={C:.2f} B")
        print(f"{'file':20s} {'orig':>7s} {'refs':>6s} {'matched':>8s} "
              f"{'H_gap':>6s} {'H_len':>6s} {'est':>8s} {'π-gain':>8s} {'%':>6s}")
        for f in files:
            data = (ROOT / "test_compare" / f).read_bytes()
            refs, gaps = collect(data, pi, idx, min_b=3)
            n = len(refs)
            matched = sum(refs)
            raw = len(data) - matched
            Hg = entropy(Counter(gaps))
            Hl = entropy(Counter(refs))
            est = raw + n * (C + (Hg + Hl) / 8)
            print(f"{f:20s} {len(data):7d} {n:6d} {matched:8d} "
                  f"{Hg:6.2f} {Hl:6.2f} {est:8.0f} {est-len(data):+8.0f} "
                  f"{100*(len(data)-est)/len(data):+5.2f}%")


if __name__ == "__main__":
    main()
