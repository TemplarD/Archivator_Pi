#!/usr/bin/env python3
"""
Исследование: variable-length π-search.

Стратегия: найти САМЫЙ ДЛИННЫЙ stretch в π для каждой позиции данных.
(вместо фикс. 2B блоков)

Источник: pifs (philipl), pi-compression (rust), clojure-pifs (bmhimes)
- https://github.com/philipl/pifs
- https://docs.rs/crate/pi-compression
- https://github.com/bmhimes/clojure-pifs
"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from compression.pi_cpp_accelerator import CPPAccelerator


def longest_match_at(data_hex_start, pi_str, max_len=16):
    """Ищем самый длинный match в π начиная с data_hex_start."""
    best_len = 0
    best_pos = -1
    # ищем все 4-char hex prefixes
    needle4 = data_hex_start[:4]
    if len(needle4) < 4:
        return 0, -1
    pos = pi_str.find(needle4)
    while pos >= 0:
        # проверяем как далеко extendится
        l = 4
        d_i = 4
        p_i = pos + 4
        while (l < max_len and d_i < len(data_hex_start)
               and p_i < len(pi_str)
               and data_hex_start[d_i] == pi_str[p_i]):
            l += 1
            d_i += 1
            p_i += 1
        if l > best_len:
            best_len = l
            best_pos = pos
        pos = pi_str.find(needle4, pos + 1)
    return best_len, best_pos  # hex length


def variable_length_search(data, pi_str, min_match=6):
    """
    Ищем максимальные stretches.
    min_match=6 hex chars (3 bytes) — минимум чтобы покрывать overhead (4B pos)
    """
    data_hex = data.hex()
    found = []
    covered = [False] * len(data)
    total_covered = 0
    pos = 0
    # для ускорения: индекс 4-hex patterns
    idx = {}
    for i in range(len(pi_str) - 3):
        k = pi_str[i:i + 4]
        if k not in idx:
            idx[k] = i

    i = 0
    while i + 2 <= len(data):  # 2 bytes = 4 hex минимум
        if covered[i]:
            i += 1
            continue
        needle4 = data_hex[i * 2:i * 2 + 4]
        ppos = idx.get(needle4)
        if ppos is not None:
            # extend
            l = 4
            d_i = i * 2 + 4
            p_i = ppos + 4
            while (l < 32 and d_i < len(data_hex)
                   and p_i < len(pi_str)
                   and data_hex[d_i] == pi_str[p_i]):
                l += 1
                d_i += 1
                p_i += 1
            bytes_covered = l // 2  # hex->bytes
            if bytes_covered >= 2:
                found.append((i, ppos, ppos + l))
                for j in range(i, i + bytes_covered):
                    covered[j] = True
                total_covered += bytes_covered
                i += bytes_covered
                continue
        i += 1

    reduction = total_covered
    return found, reduction


if __name__ == "__main__":
    acc = CPPAccelerator(use_cpp=True)
    pi = acc.generate_pi(100000, num_workers=39)
    print(f"pi(100K) length: {len(pi)}")

    test_data = open("test_compare/low_entropy.bin", "rb").read()[:5000]

    t = time.time()
    found, reducible = variable_length_search(test_data, pi, min_match=4)
    t_vl = time.time() - t
    print(f"variable-length search: {len(found)} found, {reducible}B reducible in {t_vl:.3f}s")
    # посчитать overhead: 4 байта/pos (uint32) vs 2 байта/pos (uint16)
    overhead_uint32 = len(found) * 4
    overhead_uint16 = len(found) * 2
    net_uint32 = reducible - overhead_uint32
    net_uint16 = reducible - overhead_uint16
    print(f"  net (uint32 pos): {net_uint32:+d}B | net (uint16 pos): {net_uint16:+d}B")
