#!/usr/bin/env python3
"""
Исследование: векторизованный batch π-search.
Цель: найти все 2-байтовые позиции в π за один проход.
"""
import time, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from compression.pi_cpp_accelerator import CPPAccelerator


def index_pi_hex(pi_str):
    """Индексируем все 4-char hex patterns -> positions."""
    idx = {}
    for i in range(len(pi_str) - 3):
        key = pi_str[i:i+4]
        if key not in idx:
            idx[key] = []
        idx[key].append(i)
    return idx


if __name__ == "__main__":
    acc = CPPAccelerator(use_cpp=True)
    pi = acc.generate_pi(100000, num_workers=39)
    print(f"pi length: {len(pi)}")
    test_data = open("test_compare/low_entropy.bin", "rb").read()[:2000]

    # Method A: baseline
    t = time.time()
    res_a = []
    for i in range(0, len(test_data) - 1, 2):
        pos = pi.find(test_data[i:i+2].hex())
        if pos >= 0:
            res_a.append((i, pos, pos + 4))
    t_a = time.time() - t
    print(f"Method A (str.find): {len(res_a)} found in {t_a:.3f}s")

    # Method B: dict index
    t = time.time()
    idx = index_pi_hex(pi)
    t_idx = time.time() - t
    t = time.time()
    res_b = []
    for i in range(0, len(test_data) - 1, 2):
        needle = test_data[i:i+2].hex()
        positions = idx.get(needle)
        if positions:
            res_b.append((i, positions[0], positions[0] + 4))
    t_b = time.time() - t
    print(f"Method B (dict idx): {len(res_b)} found | index: {t_idx:.3f}s, search: {t_b:.3f}s | speedup: {t_a/t_b:.1f}x")
