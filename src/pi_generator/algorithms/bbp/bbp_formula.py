#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# BBP formula (Bailey–Borwein–Plouffe) for π hex digits.
# Proper implementation with modular exponentiation to avoid overflow.
# Reference: https://en.wikipedia.org/wiki/Bailey%20Borwein%20Plouffe%20formula
import sys
from pathlib import Path

_BUILD = Path(__file__).resolve().parent.parent / "cpp_core" / "build"
if str(_BUILD) not in sys.path:
    sys.path.insert(0, str(_BUILD))

try:
    import pi_core as _pc
    _HAS_BBP = hasattr(_pc, "bbp_hex_digit")
except Exception:
    _HAS_BBP = False

BBP_COEFFS = [(4, 1), (-2, 4), (-1, 5), (-1, 6)]  # (coeff, d_offset)


def bbp_hex_digit(n: int) -> str:
    """n-th hex digit π AFTER the dot (0-indexed)."""
    if _HAS_BBP:
        try:
            return _pc.bbp_hex_digit(n)
        except Exception:
            pass
    # Python fallback — exact implementation
    return _bbp_python(n)


def bbp_hex_range(start: int, count: int) -> str:
    """count hex digits, starting from position `start` after the dot in π."""
    if _HAS_BBP:
        try:
            return _pc.bbp_hex_range(start, count)
        except Exception:
            pass
    return "".join(_bbp_python(start + i) for i in range(count))


def _bbp_python(n: int) -> str:
    """Exact BBP implementation (Python fallback)."""
    n = int(n)
    total = 0.0
    for coeff, d_off in BBP_COEFFS:
        # part 1: k=0..n, 16^(n-k) mod (8k+d) / (8k+d)  — integer power mod
        s1 = 0.0
        for k in range(n + 1):
            denom = 8 * k + d_off
            if denom <= 0:
                continue
            # 16^(n-k) mod denom
            pow_mod = pow(16, n - k, denom)
            s1 += pow_mod / denom
        # part 2: k=n+1..∞, 16^(n-k)/(8k+d)  — fractional power (very small)
        s2 = 0.0
        for k in range(n + 1, n + 100):
            denom = 8 * k + d_off
            s2 += (16.0 ** (n - k)) / denom
        total += coeff * (s1 + s2)
    # extract hex digit
    frac = total - int(total)
    if frac < 0:
        frac += 1.0
    hexval = int(frac * 16) % 16
    hexd = "0123456789abcdef"
    return hexd[hexval]


if __name__ == "__main__":
    # test: first 13 hex digits after the dot = "243f6a8885a30"
    res = bbp_hex_range(0, 13)
    expected = "243f6a8885a30"
    print(f"BBP[0:13] = {res!r}")
    print(f"Expected  = {expected!r}")
    print(f"Match: {res == expected}")