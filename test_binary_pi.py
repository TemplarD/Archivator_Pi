#!/usr/bin/env python3
"""Конвертация π в binary и поиск stretches."""

import sys
sys.path.insert(0, "src")
from pi_generator.pi_generator import PiGenerator
from pi_generator.algorithms.bbp.bbp_formula import bbp_hex_range

pg = PiGenerator("data/pi_storage")
# Получаем 1M π digits в decimal
pi_decimal = pg.generate_pi(1000000)
print(f"π decimal (first 50): {pi_decimal[:50]!r}")

# Конвертируем в binary (base 2)
# π в binary: 11.001001000011111101101010100010001... 
# Берем дробную часть после точки
frac = pi_decimal[1:]  # убираем "3."

# Переводим в binary простым способом: каждый decimal digit → 4-bit
# Но это неоптимально. Используем BBP для получения binary digits directly.

# BBP может давать hex digits. Hex → binary: каждый hex digit = 4 binary digit
# Получаем hex digits после точки
t = __import__('time').time()
hex_digits = bbp_hex_range(0, 100)  # 100 hex digits after dot
print(f"BBP hex[0:100]: {hex_digits!r} in {time.time()-t:.4f}s")

# Конвертируем hex в binary
bin_digits = ''.join(f"{int(c, 16):04b}" for c in hex_digits)
print(f"Binary first 400 bits: {bin_digits[:400]!r}")

# Ищем stretches: 8 consecutive 1s или 0s
import re
eights_ones = re.findall(r'1{8,}|0{8,}', bin_digits)
print(f"Длинные stretches (8+ одинаковых бит): {len(eights_ones)} found")
if eights_ones:
    print(f"Примеры: {eights_ones[:3]}")