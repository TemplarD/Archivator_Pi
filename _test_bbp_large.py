#!/usr/bin/env python3
"""Тест: BBP на 100M позиции + скан паттернов."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pi_generator.algorithms.bbp.bbp_formula import bbp_hex_digit, bbp_hex_range

t = time.time()
digits = bbp_hex_range(100_000_000, 8)
print(f"BBP[100M:108] = {digits!r} in {time.time()-t:.4f}s")

t = time.time()
d = bbp_hex_digit(1_000_000_000)
print(f"BBP digit[1G] = {d!r} in {time.time()-t:.6f}s")

test_data = open("test_compare/random.bin", "rb").read()[:200]
needle_hex = test_data[:4].hex()
print(f"\nИщем паттерн {needle_hex!r}...")
t = time.time()
found = -1
for pos in range(50000):
    h0 = bbp_hex_digit(pos)
    h1 = bbp_hex_digit(pos + 1)
    if h0 + h1 == needle_hex[:2]:
        found = pos
        break
print(f"Найдено на {found} за {time.time()-t:.3f}s (scan 50K)")
