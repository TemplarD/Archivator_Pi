#!/usr/bin/env python3
"""Бенчмарк: физические ядра (20) vs гипертрейдинг (39) на генерации π.

Меряет время compute_pi_universal(threads) для разных numbers_of_threads.
"""
import sys, time, io, contextlib, os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "cpp_core", "build"))
import pi_core

DIGITS = 20_000


def run(threads):
    t0 = time.time()
    calc = pi_core.PiCalculator()
    calc.set_precision(DIGITS)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        out = calc.compute_pi_universal(threads)
    return time.time() - t0, len(out)


if __name__ == "__main__":
    print(f"PiCalculator, digits={DIGITS}, hardware_threads={os.cpu_count()}")
    res = {}
    for t in (5, 10, 20, 30, 39):
        try:
            dt, n = run(t)
            res[t] = dt
            print(f"threads={t:2d}  {dt:7.2f}s  digits={n}")
        except Exception as e:
            print(f"threads={t:2d}  ERROR {e}")
    if res:
        best = min(res, key=res.get)
        print(f"\nЛучший результат: {best} потоков ({res[best]:.2f}s)")
