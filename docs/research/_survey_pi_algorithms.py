#!/usr/bin/env python3
"""Обзор методов вычисления π: реализация, проверка цифр, замер времени.

Методы (все — учебные/современные):
  1. MPFR const_pi (gmpy2)              — эталон
  2. Chudnovsky + binary splitting       — классика (1989), 14 цифр/член
  3. Ramanujan 1/π (1914)                — 8 цифр/член
  4. Machin-like (π/4 = 4atan(1/5) − atan(1/239)) — 1706
  5. Gauss–Legendre / Salamin–Brent (AGM) — 1976
  6. Spigot (Rabinowitz–Wagon, 1995)      — O(n²), без дробей
"""
import math
import sys
import time
from decimal import Decimal, getcontext

import gmpy2
from gmpy2 import mpz, mpfr, isqrt, const_pi, get_context

REF_DIGITS = 2000


def ref_pi(n):
    get_context().precision = int(3.4 * n) + 64
    s = str(mpfr(const_pi()))[:n + 1]
    return s


# ---------------------------------------------------------------- 2. Chudnovsky
def chudnovsky(digits):
    C = 640320
    C3_24 = C ** 3 // 24

    def bs(a, b):
        if b - a == 1:
            if a == 0:
                Pab = Qab = 1
            else:
                Pab = (6 * a - 5) * (2 * a - 1) * (6 * a - 1)
                Qab = a * a * a * C3_24
            Tab = Pab * (13591409 + 545140134 * a)
            if a & 1:
                Tab = -Tab
        else:
            m = (a + b) // 2
            Pam, Qam, Tam = bs(a, m)
            Pmb, Qmb, Tmb = bs(m, b)
            Pab = Pam * Pmb
            Qab = Qam * Qmb
            Tab = Qmb * Tam + Pam * Tmb
        return Pab, Qab, Tab

    terms = digits // 14 + 2
    P, Q, T = bs(0, terms)
    one = mpz(10) ** digits
    sqrtC = isqrt(10005 * one * one)
    pi_scaled = (Q * 426880 * sqrtC) // T
    s = str(pi_scaled)
    return s[0] + "." + s[1:]


# ---------------------------------------------------------------- 3. Ramanujan
def ramanujan(digits):
    getcontext().prec = digits + 20
    terms = digits // 8 + 2
    # 1/π = (2√2/9801) Σ (4n)! (1103 + 26390n) / ((n!)^4 396^{4n})
    total = Decimal(0)
    import math as m
    for n in range(terms):
        num = Decimal(m.factorial(4 * n)) * (1103 + 26390 * n)
        den = Decimal(m.factorial(n) ** 4) * Decimal(396) ** (4 * n)
        total += num / den
    val = total * Decimal(2) * Decimal(2).sqrt() / Decimal(9801)
    pi = Decimal(1) / val
    return str(+pi)


# ---------------------------------------------------------------- 4. Machin
def machin(digits):
    getcontext().prec = digits + 20

    def atan_inv(x):
        # atan(1/x) = Σ (-1)^k / ((2k+1) x^(2k+1))
        x = Decimal(x)
        x2 = x * x
        term = Decimal(1) / x
        s = term
        k = 1
        while True:
            term /= x2
            d = term / (2 * k + 1)
            if d == 0:
                break
            s += -d if k & 1 else d
            k += 1
        return s

    pi = Decimal(16) * atan_inv(5) - Decimal(4) * atan_inv(239)
    return str(+pi)


# ---------------------------------------------------------------- 5. AGM
def agm(digits):
    get_context().precision = int(3.4 * digits) + 64
    one = mpfr(1)
    two = mpfr(2)
    a = one
    b = one / gmpy2.sqrt(two)
    t = mpfr(1) / 4
    p = one
    for _ in range(int(math.log2(digits)) + 4):
        an = (a + b) / 2
        b = gmpy2.sqrt(a * b)
        t = t - p * (a - an) ** 2
        a = an
        p = p * 2
    pi = (a + b) ** 2 / (4 * t)
    return str(pi)


# ---------------------------------------------------------------- 6. Spigot
def spigot(n):
    """Rabinowitz–Wagon spigot (классическая форма), n цифр после запятой."""
    k, a, b, a1, b1 = 2, 4, 1, 12, 4
    out = []
    while len(out) < n + 1:
        p, q, k = k * k, 2 * k + 1, k + 1
        a, b, a1, b1 = a1, b1, p * a + q * a1, p * b + q * b1
        d, d1 = a // b, a1 // b1
        while d == d1 and len(out) < n + 1:
            out.append(str(d))
            a, a1 = 10 * (a % b), 10 * (a1 % b1)
            d, d1 = a // b, a1 // b1
    s = "".join(out)
    return s[0] + "." + s[1:]


def norm(s, n):
    return s.replace(".", "")[:n]


def main():
    ref = norm(ref_pi(REF_DIGITS), REF_DIGITS)
    print(f"эталон (MPFR const_pi): {ref[:32]}...\n")
    methods = [
        ("Chudnovsky BS", chudnovsky),
        ("Ramanujan", ramanujan),
        ("Machin", machin),
        ("Gauss-Legendre AGM", agm),
        ("Spigot RW", spigot),
    ]
    print(f"{'метод':22s} {'цифр':>6s} {'время, с':>9s} {'совпало':>8s}")
    for name, fn in methods:
        n = 200 if name == "Spigot RW" else REF_DIGITS
        t0 = time.time()
        s = fn(n)
        dt = time.time() - t0
        ok = norm(s, n) == ref[:n]
        print(f"{name:22s} {n:6d} {dt:9.3f} {str(ok):>8s}")

    # --- масштаб: Chudnovsky на 100k цифр
    t0 = time.time()
    s = chudnovsky(100_000)
    print(f"\nChudnovsky 100 000 цифр: {time.time()-t0:.2f} с")


if __name__ == "__main__":
    sys.exit(main())
