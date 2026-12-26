"""Оптимальный разбор (DP) покрытия файла ссылками в π + статистика «склейки».

Жадный поиск берёт самый длинный матч в каждой позиции. Здесь перебираются ВСЕ
варианты покрытия: dp[i] = min( литерал(8 бит) + dp[i+1],
                                min по матчам (len,p): cost(p) + framing + dp[i+len] ).
Стоимость ссылки = 1 бит тира + bits позиции (near/far), framing ≈ 3 бита
(измерено на v6c: meta ≈ 0.18 Б на ссылку).
"""
from __future__ import annotations

import math

import numpy as np

from .v6c_fast import codes3

FRAMING_BITS = 3.0
LITERAL_BITS = 8.0


def all_matches(data: bytes, buf: bytes, index, max_match: int = 64,
                max_cands: int = 16):
    """dict: позиция -> список (len, pos, far_flag) — лучший матч на каждый тир."""
    sc, sp = index
    n = len(data)
    D = len(buf)
    dc = codes3(data)
    left = np.searchsorted(sc, dc, side="left")
    right = np.searchsorted(sc, dc, side="right")
    out = {}
    for i in np.flatnonzero((right - left) > 0):
        i = int(i)
        a, b = int(left[i]), int(right[i])
        best = {}
        for p in sp[a:min(b, a + max_cands)]:
            p = int(p)
            l = 3
            while (i + l < n and p + l < D and data[i + l] == buf[p + l]
                   and l < max_match):
                l += 1
            best.setdefault(p, l)
        out[i] = best
    return out


def _parse(matches, n, near, D, framing=FRAMING_BITS, lit=LITERAL_BITS):
    full_bits = max(1, math.ceil(math.log2(D)))
    near_bits = max(1, math.ceil(math.log2(near)))
    dp = [0.0] * (n + 1)
    nxt = [None] * n
    for i in range(n - 1, -1, -1):
        best = lit + dp[i + 1]
        ch = None
        for p, l in matches.get(i, {}).items():
            if l < 3:
                continue
            cost = (1 if near < D else 0) + (full_bits if p >= near else near_bits) + framing
            c = cost + dp[i + l]
            if c < best:
                best, ch = c, (l, p)
        dp[i] = best
        nxt[i] = ch
    refs = []
    i = 0
    while i < n:
        ch = nxt[i]
        if ch:
            l, p = ch
            refs.append((i, l, 0, p))
            i += l
        else:
            i += 1
    return refs, dp[0] / 8.0


def greedy_refs(data: bytes, buf: bytes, index, near: int, max_match: int = 64):
    """Жадный разбор тем же набором матчей (для сравнения)."""
    from .v6c_fast import find_refs_np
    return find_refs_np(data, buf, index, near, max_match=max_match)


def dp_refs(data: bytes, buf: bytes, index, near: int, max_match: int = 64):
    m = all_matches(data, buf, index, max_match=max_match)
    return _parse(m, len(data), near, len(buf))[0]
