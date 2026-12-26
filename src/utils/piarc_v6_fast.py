"""Быстрый поиск ссылок в большом hex-π словаре (numpy, D до 10^8).

Питоновский dict-индекс на 100M цифр съедает гигабайты и минуты,
поэтому здесь: коды 4-граммов считаются numpy-массивами, группировка —
argsort по кодам только для нужных (из данных) 4-граммов.
"""
from __future__ import annotations

from typing import List, Tuple

import numpy as np

_LUT = np.zeros(256, dtype=np.uint8)
for _i, _ch in enumerate(b"0123456789abcdef"):
    _LUT[_ch] = _i


def nibbles(pi_hex: str) -> np.ndarray:
    return _LUT[np.frombuffer(pi_hex.encode(), dtype=np.uint8)]


def codes4(nib: np.ndarray) -> np.ndarray:
    """uint32-коды всех 4-граммов подряд."""
    return ((nib[:-3].astype(np.uint32) << 12) |
            (nib[1:-2].astype(np.uint32) << 8) |
            (nib[2:-1].astype(np.uint32) << 4) |
            nib[3:].astype(np.uint32))


def find_refs_np(data: bytes, pi_hex: str, codes: np.ndarray | None = None,
                 min_bytes: int = 3, max_match_hex: int = 64,
                 max_cands: int = 2048) -> List[Tuple[int, int, int]]:
    """Возвращает [(byte_offset, nbytes, pi_pos)] — жадный longest-match."""
    if codes is None:
        codes = codes4(nibbles(pi_hex))
    d = data.hex()
    dn = _LUT[np.frombuffer(d.encode(), dtype=np.uint8)]
    dcodes = codes4(dn)
    wanted = np.zeros(65536, dtype=bool)
    wanted[np.unique(dcodes)] = True

    sel = wanted[codes]
    positions = np.flatnonzero(sel).astype(np.int64)
    pcs = codes[positions]
    order = np.argsort(pcs, kind="stable")
    spos = positions[order].astype(np.int64)
    scodes = pcs[order]
    bounds = np.searchsorted(scodes, np.arange(65537))

    refs: List[Tuple[int, int, int]] = []
    n = len(d)
    D = len(pi_hex)
    i = 0
    while i + 4 <= n:
        key = int(d[i:i + 4], 16)
        if wanted[key]:
            a, b = int(bounds[key]), int(bounds[key + 1])
            cand = spos[a:b][:max_cands]
            best = 0
            bestp = -1
            for p in cand:
                p = int(p)
                l = 4
                while (i + l < n and p + l < D
                       and d[i + l] == pi_hex[p + l] and l < max_match_hex):
                    l += 1
                if l > best:
                    best = l
                    bestp = p
            best -= best % 2
            if best // 2 >= min_bytes:
                refs.append((i // 2, best // 2, bestp))
                i += best
                continue
        i += 2
    return refs
