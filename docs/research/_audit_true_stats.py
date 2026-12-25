#!/usr/bin/env python3
"""Эксперимент: истинная статистика совпадений данных в π (1M цифр).

Ключевое отличие от текущего variable_length_search: для каждого 4-hex ключа
проверяются ВСЕ его вхождения в π (а не только первое), и берётся максимальное
продолжение.
"""
import sys, time, json
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from compression.pi_cpp_accelerator import CPPAccelerator


def build_full_index(pi, k=4):
    idx = defaultdict(list)
    for i in range(len(pi) - k + 1):
        idx[pi[i:i + k]].append(i)
    return idx


def longest_match(dh, i, pi, positions, k=4):
    best = 0
    best_pos = -1
    n = len(dh)
    for p in positions:
        l = 0
        while i + l < n and p + l < len(pi) and dh[i + l] == pi[p + l]:
            l += 1
        if l > best:
            best, best_pos = l, p
    return best, best_pos


def main():
    acc = CPPAccelerator(use_cpp=True)
    pi = acc.generate_pi(1_000_000, num_workers=39)
    print("pi:", len(pi))
    t0 = time.time()
    idx = build_full_index(pi, 4)
    print("index built: %d keys, %.2fs, avg occ=%.1f" %
          (len(idx), time.time() - t0, len(pi) / len(idx)))

    for name in ["text_utf8.txt", "low_entropy.bin", "random.bin",
                 "text_repeated.txt", "long_repeat.bin"]:
        data = (ROOT / "test_compare" / name).read_bytes()
        dh = data.hex()
        t0 = time.time()
        hist = defaultdict(int)          # length(hex) -> count
        total_hex_cover = 0
        i = 0
        covered = [False] * len(data)
        stretches = []
        while i < len(data) - 1:
            key = dh[i * 2:i * 2 + 4]
            positions = idx.get(key)
            if positions:
                l, p = longest_match(dh, i * 2, pi, positions, 4)
                if l >= 4:
                    bl = l // 2
                    hist[l] += 1
                    stretches.append((i, p, l))
                    for j in range(i, min(i + bl, len(data))):
                        covered[j] = True
                    i += max(1, bl)
                    continue
            i += 1
        cov = sum(covered) / len(data)
        total_hex_cover = sum(k for k in hist)
        # сколько байт реально экономится при overhead 4 байта на stretch
        saved_bytes = sum((l // 2) for (_, _, l) in stretches)
        cost_bytes = 4 * len(stretches)
        print(f"\n=== {name}: {len(data)}B  ({time.time()-t0:.1f}s)")
        print("   покрытие: %.1f%%  stretches=%d" % (cov * 100, len(stretches)))
        print("   saved=%dB cost=%dB  net=%+dB" % (saved_bytes, cost_bytes,
                                                   saved_bytes - cost_bytes))
        hist_sorted = sorted(hist.items())
        print("   длина(match hex)->кол-во:",
              ", ".join(f"{k}:{v}" for k, v in hist_sorted[-12:]))
        mx = max((l for _, _, l in stretches), default=0)
        print("   max match: %d hex = %.1f B" % (mx, mx / 2))
        # профит только при длине >= 5 байт (10 hex)
        good = [l for (_, _, l) in stretches if l >= 10]
        print("   matches >=10 hex (>=5B): %d" % len(good))


if __name__ == "__main__":
    main()
