#!/usr/bin/env python3
"""Симуляция: проверяет модель v2 на случайном «π-подобном» потоке.

Берём случайную hex-строку длины D (статистически = hex-цифры π при гипотезе
нормальности) и случайные данные N байт. Ищем greedy longest-match, считаем
матчи и выигрыш при энтропийной стоимости ссылки C = log2(D)/8 байт.
"""
import random
from collections import defaultdict

HEX = "0123456789abcdef"


def run(D, N, seed=1):
    rnd = random.Random(seed)
    pi = ''.join(rnd.choice(HEX) for _ in range(D))
    data = bytes(rnd.randrange(256) for _ in range(N))
    dh = data.hex()

    idx = defaultdict(list)
    for i in range(len(pi) - 3):
        idx[pi[i:i + 4]].append(i)

    i = 0
    matches = []
    while i < len(dh) - 8:
        pos = idx.get(dh[i:i + 4])
        best = 0
        if pos:
            for p in pos:
                l = 0
                while i + l < len(dh) and p + l < len(pi) and dh[i + l] == pi[p + l]:
                    l += 1
                if l > best:
                    best = l
        if best >= 4:
            matches.append(best)
            i += best
        else:
            i += 2

    C = (D.bit_length()) / 8.0
    savings = sum(max(0, l / 2 - C) for l in matches)
    return matches, C, savings


if __name__ == "__main__":
    N = 12000
    for D in (1_000_000, 4_000_000):
        matches, C, sav = run(D, N)
        cov = sum(matches) / 2
        print(f"D={D:9d}  C={C:.2f}B  матчей={len(matches)}  "
              f"покрыто={cov:.0f}B  max={max(matches) if matches else 0} hex  "
              f"выигрыш(энтр.ссылка)={sav:.0f}B  "
              f"= {100*sav/N:.2f}% от файла")
