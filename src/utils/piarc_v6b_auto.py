"""Авто-тюнинг PIARC v6b: перебор D (размер словаря π, байты) и XOR-ключей.

Возвращает лучший архив и параметры (D_bytes, key).
"""
from __future__ import annotations

from .piarc_v6b import encode as enc_b

D_OPTIONS = (125_000, 250_000, 500_000, 1_000_000, 2_000_000)
KEY_OPTIONS = (1, 16, 64)


def auto_encode(data: bytes, pi_bytes: bytes, d_options=D_OPTIONS,
                key_options=KEY_OPTIONS, min_bytes: int = 3):
    """Перебирает D и число ключей, возвращает (blob, info)."""
    best = None
    for D in d_options:
        if D > len(pi_bytes):
            continue
        pi = pi_bytes[:D]
        for keys in key_options:
            blob = enc_b(data, pi, min_bytes=min_bytes, xor_keys=keys)
            if best is None or len(blob) < len(best[0]):
                best = (blob, {"D_bytes": D, "xor_keys": keys})
    return best
