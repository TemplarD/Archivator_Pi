"""PIARC v6 — формат с энтропийным кодированием обрамления (range coder).

Отличия от v5: разрывы (gap) и длины ссылок кодируются адаптивным бинарным
range-coder'ом (src/utils/range_coder.py), а не фиксированными битами/varint.
Позиции — потоком по ceil(log2 D) бит. Непокрытые байты — литералами.

Структура архива:
    b'PIAR6\\x00'                 magic (6)
    varint D                     число hex-цифр π
    varint n_refs                число ссылок
    varint orig_len              длина оригинала
    varint meta_len              длина range-coded метаданных
    varint pbits                 бит на позицию
    meta  (meta_len байт)        range-coded: (gap, len) × n_refs, затем tail_gap
    positions (n_refs*pbits бит)
    raw  (orig_len - Σlen байт)  литералы

Ссылка = (pi_pos, nbytes): начало + длина; конец = pi_pos + 2*nbytes (hex-символы).
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import List, Tuple

from .range_coder import (RangeEncoder, RangeDecoder, UIntModel,
                          encode_uint, decode_uint)

MAGIC = b"PIAR6\x00"
MAX_MATCH_HEX = 64


# ------------------------------------------------------------------ поиск
def _build_index(pi_hex: str, k: int = 4):
    idx = defaultdict(list)
    for i in range(len(pi_hex) - k + 1):
        idx[pi_hex[i:i + k]].append(i)
    return idx


def find_refs(data: bytes, pi_hex: str, min_bytes: int = 3,
              max_match_hex: int = MAX_MATCH_HEX, index=None):
    """Greedy longest-match. Возвращает [(byte_offset, nbytes, pi_pos)] и покрытие."""
    dh = data.hex()
    n = len(dh)
    idx = index if index is not None else _build_index(pi_hex)
    refs: List[Tuple[int, int, int]] = []
    i = 0
    while i + 4 <= n:
        ps = idx.get(dh[i:i + 4])
        best = 0
        best_pos = -1
        if ps:
            for p in ps:
                l = 4
                while (i + l < n and p + l < len(pi_hex) and dh[i + l] == pi_hex[p + l]
                       and l < max_match_hex):
                    l += 1
                if l > best:
                    best = l
                    best_pos = p
        best -= best % 2                      # выравнивание по байту
        if best // 2 >= min_bytes:
            refs.append((i // 2, best // 2, best_pos))
            i += best
        else:
            i += 2
    return refs


# ------------------------------------------------------------------ varint
def _wv(buf: bytearray, v: int):
    while True:
        b = v & 0x7F
        v >>= 7
        if v:
            buf.append(b | 0x80)
        else:
            buf.append(b)
            return


def _rv(data: bytes, pos: int):
    v = 0
    shift = 0
    while True:
        b = data[pos]
        pos += 1
        v |= (b & 0x7F) << shift
        if not (b & 0x80):
            return v, pos
        shift += 7


# ------------------------------------------------------------------ encode
def encode(data: bytes, pi_hex: str, min_bytes: int = 3,
           max_match_hex: int = MAX_MATCH_HEX) -> bytes:
    refs = find_refs(data, pi_hex, min_bytes=min_bytes,
                     max_match_hex=max_match_hex)
    return encode_refs(data, pi_hex, refs)


def encode_refs(data: bytes, pi_hex: str, refs) -> bytes:
    """Упаковка готового списка ссылок [(byte_off, nbytes, pi_pos)]."""
    D = len(pi_hex)
    pbits = max(1, math.ceil(math.log2(D))) if D > 1 else 1

    # метаданные: (gap, len) по ссылкам + хвостовой gap
    enc = RangeEncoder()
    m_gap = UIntModel()
    m_len = UIntModel()
    prev_end = 0
    for off, ln, _pos in refs:
        gap = off - prev_end
        encode_uint(enc, m_gap, gap)
        encode_uint(enc, m_len, ln)
        prev_end = off + ln
    encode_uint(enc, m_gap, len(data) - prev_end)
    meta = enc.finish()

    # позиции — плотная упаковка pbits бит на ссылку
    pos_bits = bytearray()
    acc = 0
    nacc = 0
    for _off, _ln, pos in refs:
        acc = (acc << pbits) | pos
        nacc += pbits
        while nacc >= 8:
            nacc -= 8
            pos_bits.append((acc >> nacc) & 0xFF)
    if nacc:
        pos_bits.append((acc << (8 - nacc)) & 0xFF)

    # литералы
    raw = bytearray()
    prev_end = 0
    for off, ln, _pos in refs:
        raw += data[prev_end:off]
        prev_end = off + ln
    raw += data[prev_end:]

    out = bytearray(MAGIC)
    for v in (D, len(refs), len(data), len(meta), pbits):
        _wv(out, v)
    out += meta
    out += pos_bits
    out += raw
    return bytes(out)


# ------------------------------------------------------------------ decode
def decode(blob: bytes, pi_hex: str) -> bytes:
    if not blob.startswith(MAGIC):
        raise ValueError("not a PIARC v6 archive")
    p = len(MAGIC)
    D, p = _rv(blob, p)
    n_refs, p = _rv(blob, p)
    orig_len, p = _rv(blob, p)
    meta_len, p = _rv(blob, p)
    pbits, p = _rv(blob, p)

    if D != len(pi_hex):
        raise ValueError(f"π mismatch: archive D={D}, given {len(pi_hex)}")

    meta = blob[p:p + meta_len]
    p += meta_len
    dec = RangeDecoder(meta)
    m_gap = UIntModel()
    m_len = UIntModel()
    pairs = []
    for _ in range(n_refs):
        gap = decode_uint(dec, m_gap)
        ln = decode_uint(dec, m_len)
        pairs.append((gap, ln))
    tail_gap = decode_uint(dec, m_gap)

    # позиции
    pos_bytes_len = (n_refs * pbits + 7) // 8
    posblob = blob[p:p + pos_bytes_len]
    p += pos_bytes_len
    positions = []
    acc = 0
    nacc = 0
    bi = 0
    for _ in range(n_refs):
        while nacc < pbits:
            acc = (acc << 8) | posblob[bi]
            bi += 1
            nacc += 8
        nacc -= pbits
        positions.append((acc >> nacc) & ((1 << pbits) - 1))
        acc &= (1 << nacc) - 1

    raw = blob[p:]
    rp = 0
    out = bytearray()
    for (gap, ln), pos in zip(pairs, positions):
        out += raw[rp:rp + gap]
        rp += gap
        out += bytes.fromhex(pi_hex[pos:pos + 2 * ln])
    out += raw[rp:rp + tail_gap]
    if len(out) != orig_len:
        raise ValueError(f"length mismatch {len(out)} != {orig_len}")
    return bytes(out)
