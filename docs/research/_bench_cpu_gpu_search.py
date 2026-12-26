#!/usr/bin/env python3
"""CPU-сканирование 4-hex по π (numpy) vs GPU (Vulkan/HIP) — база для гибрида.

Меpяет throughput CPU-пути и считает, как делить работу между GPU и CPU,
чтобы обе стороны финишировали одновременно.
"""
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PI_HEX = Path("/tmp/pi_hex.txt")
NEEDLES = Path("/tmp/needles.txt")

GPU_VULKAN_MBS = 892.0    # замер vk_find4 (1M hex-цифр, 0.0011 с)
GPU_HIP_MBS = 143.1       # замер hip_find4 (1M hex-цифр, 0.0070 с)


def cpu_scan(pi_nib: np.ndarray, mask: np.ndarray) -> int:
    """Векторный поиск 4-граммов: v = a<<12|b<<8|c<<4|d, затем mask[v]."""
    v = (pi_nib[:-3].astype(np.uint32) << 12) | \
        (pi_nib[1:-2].astype(np.uint32) << 8) | \
        (pi_nib[2:-1].astype(np.uint32) << 4) | \
        pi_nib[3:].astype(np.uint32)
    return int(mask[v].sum())


def main():
    pi_hex = PI_HEX.read_text().strip()
    needles = set(NEEDLES.read_text().split())
    lut = np.zeros(256, dtype=np.uint8)
    for i, ch in enumerate(b"0123456789abcdef"):
        lut[ch] = i
    pi_nib = lut[np.frombuffer(pi_hex.encode(), dtype=np.uint8)]
    mask = np.zeros(65536, dtype=np.uint8)
    for n in needles:
        if len(n) == 4:
            mask[int(n, 16)] = 1
    print(f"π: {len(pi_nib)} hex-цифр, needles: {sum(1 for n in needles if len(n)==4)}")

    # --- CPU (numpy) замер
    t0 = time.time()
    hits = cpu_scan(pi_nib, mask)
    dt = time.time() - t0
    mb = len(pi_nib) / 1e6
    cpu_mbs = mb / dt
    print(f"CPU numpy: hits={hits} за {dt:.4f} с → {cpu_mbs:.1f} МБ/с")

    # --- гибридное распределение
    for name, gpu_mbs in (("vulkan", GPU_VULKAN_MBS), ("hip", GPU_HIP_MBS)):
        # доля данных GPU = gpu/(gpu+cpu)
        share = gpu_mbs / (gpu_mbs + cpu_mbs)
        t_total = mb / (gpu_mbs + cpu_mbs)
        print(f"гибрид {name:6s}+CPU: GPU берёт {share*100:5.1f}% ({mb*share:.2f} МБ), "
              f"CPU {100-share*100:5.1f}% → суммарно {t_total*1000:.2f} мс "
              f"({gpu_mbs+cpu_mbs:.0f} МБ/с суммарно)")

    # --- чисто GPU/CPU для сравнения
    print(f"только GPU vulkan: {mb/GPU_VULKAN_MBS*1000:.2f} мс; "
          f"только GPU hip: {mb/GPU_HIP_MBS*1000:.2f} мс; "
          f"только CPU: {dt*1000:.2f} мс")


if __name__ == "__main__":
    sys.exit(main())
