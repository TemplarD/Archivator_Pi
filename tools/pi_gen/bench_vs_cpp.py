#!/usr/bin/env python3
"""Сравнение генераторов π: старый C++ (cpu_chudnovsky.so, decimal) vs новый C/GMP (chud, hex).

Нормируем на биты: 1 hex-цифра = 4 бита, 1 decimal-цифра = log2(10) = 3.3219 бита.
"""
import ctypes
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OLD = ROOT / "src" / "pi_generator" / "algorithms" / "native" / "cpu_chudnovsky.so"
NEW = ROOT / "tools" / "pi_gen" / "chud"


def bench_old(digits: int, workers: int = 1):
    lib = ctypes.CDLL(str(OLD))
    lib.generate_pi_digits.restype = ctypes.c_char_p
    lib.generate_pi_digits.argtypes = [ctypes.c_int, ctypes.c_int]
    t0 = time.time()
    res = lib.generate_pi_digits(digits, workers)
    dt = time.time() - t0
    n = len(res) if res else 0
    return dt, n


def bench_new(n_hex: int):
    t0 = time.time()
    subprocess.run([str(NEW), str(n_hex), "/tmp/_cmp_pi.bin"],
                   capture_output=True, check=True)
    return time.time() - t0


def main():
    print(f"{'N':>12s} {'старый C++':>28s} {'новый C/GMP':>28s}  выигрыш")
    for n in (100_000, 1_000_000, 10_000_000):
        dt_old, got = bench_old(n, 1)
        bits_old = got * 3.321928
        dt_new = bench_new(n)                     # столько же цифр, но hex
        bits_new = n * 4
        print(f"{n:12,d} {dt_old:8.2f} с ({got:>10,d} dec) {dt_new:8.2f} с ({n:>10,d} hex) "
              f"×{dt_old/max(dt_new,1e-9):.1f} по времени | "
              f"{bits_old/max(dt_old,1e-9)/1e6:.2f} vs {bits_new/max(dt_new,1e-9)/1e6:.2f} Мбит/с")


if __name__ == "__main__":
    main()
