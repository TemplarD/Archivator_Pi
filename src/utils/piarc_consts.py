"""Дополнительные константы как словари (наравне с π): 2π, π/2, π², √2, e, φ, ln2.

Строятся через gmpy2 (MPFR) и кэшируются в data/pi_storage/const_<name>_<n>.bin.
Если gmpy2 недоступен — доступна только π (из hex-кэша).
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "pi_storage"

NAMES = ["pi", "2pi", "pi/2", "pi^2", "sqrt2", "e", "phi", "ln2"]


def _build(name: str, n_bytes: int) -> bytes:
    import gmpy2
    from gmpy2 import mpz, floor, const_pi, get_context

    n_hex = 2 * n_bytes
    get_context().precision = int(4 * n_hex * 1.2) + 512
    pi = const_pi()
    vals = {
        "pi": pi, "2pi": pi * 2, "pi/2": pi / 2, "pi^2": pi * pi,
        "sqrt2": gmpy2.sqrt(2), "e": gmpy2.exp(1),
        "phi": (1 + gmpy2.sqrt(5)) / 2, "ln2": gmpy2.log(2),
    }
    v = vals[name]
    frac = v - floor(v)
    digits = mpz(floor(frac * mpz(16) ** n_hex)).digits(16).rjust(n_hex, "0")
    return bytes.fromhex(digits[:n_hex])


def get_constant(name: str, n_bytes: int) -> bytes:
    """Байты константы (кэш → генерация)."""
    p = CACHE / f"const_{name.replace('/', '_').replace('^', 'p')}_{n_bytes}.bin"
    if p.exists():
        buf = p.read_bytes()
        if len(buf) >= n_bytes:
            return buf[:n_bytes]
    buf = _build(name, n_bytes)
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        p.write_bytes(buf)
    except Exception:
        pass
    return buf


def available() -> list[str]:
    try:
        import gmpy2  # noqa: F401
        return list(NAMES)
    except Exception:
        return ["pi"]
