"""Быстрый (numpy) поиск ссылок для v6c: тот же жадный отбор по цене, но
кандидаты ищутся векторизованно (searchsorted по отсортированным кодам словаря).

Индекс словаря строится один раз на (константа, D) и кэшируется:
    idx = build_index(buf)  ->  (sorted_codes, sorted_pos)
"""
from __future__ import annotations

import math

import numpy as np

FRAMING_BITS = 4


def codes3(buf: bytes) -> np.ndarray:
    a = np.frombuffer(buf, dtype=np.uint8).astype(np.uint32)
    return (a[:-2] << 16) | (a[1:-1] << 8) | a[2:]


def build_index(buf: bytes):
    c = codes3(buf)
    order = np.argsort(c, kind="stable")
    return c[order], order.astype(np.int64)


def find_refs_np(data: bytes, buf: bytes, index, near: int,
                 max_match: int = 64, max_cands: int = 24):
    sc, sp = index
    D = len(buf)
    n = len(data)
    if n < 3:
        return []
    full_bits = max(1, math.ceil(math.log2(D)))
    near_bits = max(1, math.ceil(math.log2(near)))
    tiered = near < D

    dc = codes3(data)
    left = np.searchsorted(sc, dc, side="left")
    right = np.searchsorted(sc, dc, side="right")
    counts = right - left
    pos_with = np.flatnonzero(counts > 0)

    # быстрый доступ: позиция -> (left, right)
    cand = {int(p): (int(left[p]), int(right[p])) for p in pos_with}

    refs = []
    i = 0
    while i + 3 <= n:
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
            l = 3
            while (i + l < n and p + l < D and data[i + l] == buf[p + l]
                   and l < max_match):
                l += 1
            far = p >= near
            cost = (1 if tiered else 0) + (full_bits if far else near_bits)
            gain = 8 * l - cost - FRAMING_BITS
            if best_gain is None or gain > best_gain:
                best_gain, best, bestp = gain, l, p
        if best_gain is not None and best_gain > 0:
            refs.append((i, best, 0, bestp))
            i += best
        else:
            i += 1
    return refs
