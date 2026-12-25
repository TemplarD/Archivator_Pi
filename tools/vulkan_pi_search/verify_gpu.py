#!/usr/bin/env python3
"""Проверка корректности Vulkan-ядра find4: сверка с CPU-подсчётом."""
from pathlib import Path

pi = Path("/tmp/pi_hex.txt").read_text().strip()
needles = set(Path("/tmp/needles.txt").read_text().split())
cnt = sum(1 for i in range(len(pi) - 3) if pi[i:i + 4] in needles)
print("CPU count of 4-hex needle occurrences:", cnt)
print("GPU reported (из vk_find4): 115115")
