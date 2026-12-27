"""Быстрый (numpy) поиск ссылок для v6c/v6d: жадный отбор по цене, кандидаты — searchsorted.

Индекс словаря строится один раз на (константа, D, k) и кэшируется:
    idx = build_index(buf, k)  ->  (sorted_codes, sorted_pos)
k — длина паттерна: 3 (по умолчанию) или 2 (биграммы: с дедупликацией позиций ссылка
стоит ~11 бит, поэтому 2 байта = 16 бит уже окупаются; это дало +74 % на text_utf8).
"""
from __future__ import annotations

import math

import numpy as np

FRAMING_BITS = 4


def codes_k(buf: bytes, k: int) -> np.ndarray:
    a = np.frombuffer(buf, dtype=np.uint8).astype(np.uint32)
    m = len(a) - k + 1
    c = a[:m].copy()
    for j in range(1, k):
        c = (c << 8) | a[j:m + j]
    return c


def codes3(buf: bytes) -> np.ndarray:
    return codes_k(buf, 3)


def build_index(buf: bytes, k: int = 3):
    c = codes_k(buf, k)
    order = np.argsort(c, kind="stable")
    return c[order], order.astype(np.int64)


def find_refs_np(data: bytes, buf: bytes, index, near: int,
                 max_match: int = 64, max_cands: int = 24,
                 ref_cost: float | None = None, k: int = 3):
    sc, sp = index
    D = len(buf)
    n = len(data)
    if n < k:
        return []
    full_bits = max(1, math.ceil(math.log2(D)))
    near_bits = max(1, math.ceil(math.log2(near)))
    tiered = near < D

    dc = codes_k(data, k)
    left = np.searchsorted(sc, dc, side="left")
    right = np.searchsorted(sc, dc, side="right")
    counts = right - left
    pos_with = np.flatnonzero(counts > 0)

    # быстрый доступ: позиция -> (left, right)
    cand = {int(p): (int(left[p]), int(right[p])) for p in pos_with}

    refs = []
    i = 0
    while i + k <= n:
        sl = cand.get(i)
        if sl is None:
            i += 1
            continue
        a, b = sl
        best = 0
        bestp = -1
        best_gain = None
        for p in sp[a:min(b, a + max_cands)]:
            p = int(p)
            l = k
            while (i + l < n and p + l < D and data[i + l] == buf[p + l]
                   and l < max_match):
                l += 1
            far = p >= near
            if ref_cost is None:
                cost = (1 if tiered else 0) + (full_bits if far else near_bits)
            else:
                cost = ref_cost
            gain = 8 * l - cost - FRAMING_BITS
            if best_gain is None or gain > best_gain:
                best_gain, best, bestp = gain, l, p
        if best_gain is not None and best_gain > 0:
            refs.append((i, best, 0, bestp))
            i += best
        else:
            i += 1
    return refs
