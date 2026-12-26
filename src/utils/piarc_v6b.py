"""PIARC v6b — байтовый словарь π (base-256) + XOR-режим.

Отличия от v6:
  • π хранится как БАЙТЫ (2 hex-цифры = 1 байт) → pbits = ceil(log2 D/2),
    т.е. на 1 бит меньше на ссылку при том же алфавите совпадений
    (матч 3 Б в байтовом словаре == матч 6 hex в hex-словаре);
  • XOR-ключ выбирается перебором (по умолчанию 16 значений) и пишется в заголовок;
  • индекс 3-граммов по int-ключам (быстро, без строковых срезов).

Формат:
    b'PIAR6B\\x00'
    varint D            размер словаря π в байтах
    varint n_refs
    varint orig_len
    varint meta_len
    varint pbits        бит на позицию
    byte   xor_key
    meta   (range-coded: (gap, len) × n_refs, tail_gap)
    positions (n_refs × pbits бит)
    raw    (литералы, уже XOR-нутые)
"""
from __future__ import annotations

import math
from collections import defaultdict

from .range_coder import (RangeEncoder, RangeDecoder, UIntModel,
                          encode_uint, decode_uint)

MAGIC = b"PIAR6B\x00"
MAX_MATCH = 64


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


def _index3(pi: bytes):
    n = len(pi) - 2
    idx = defaultdict(list)
    for i in range(n):
        idx[(pi[i] << 16) | (pi[i + 1] << 8) | pi[i + 2]].append(i)
    return idx


def find_refs_bytes(data: bytes, pi: bytes, index=None,
                    min_bytes: int = 3, max_match: int = MAX_MATCH):
    idx = index if index is not None else _index3(pi)
    n = len(data)
    D = len(pi)
    refs = []
    i = 0
    while i + 3 <= n:
        key = (data[i] << 16) | (data[i + 1] << 8) | data[i + 2]
        ps = idx.get(key)
        best = 0
        bestp = -1
        if ps:
            for p in ps:
                l = 3
                while (i + l < n and p + l < D and data[i + l] == pi[p + l]
                       and l < max_match):
                    l += 1
                if l > best:
                    best = l
                    bestp = p
        if best >= min_bytes:
            refs.append((i, best, bestp))
            i += best
        else:
            i += 1
    return refs


def encode_refs(data: bytes, pi: bytes, refs) -> bytes:
    D = len(pi)
    pbits = max(1, math.ceil(math.log2(D))) if D > 1 else 1

    enc = RangeEncoder()
    m_gap, m_len = UIntModel(), UIntModel()
    prev = 0
    for off, ln, _p in refs:
        encode_uint(enc, m_gap, off - prev)
        encode_uint(enc, m_len, ln)
        prev = off + ln
    encode_uint(enc, m_gap, len(data) - prev)
    meta = enc.finish()

    pos_bits = bytearray()
    acc = nacc = 0
    for _o, _l, p in refs:
        acc = (acc << pbits) | p
        nacc += pbits
        while nacc >= 8:
            nacc -= 8
            pos_bits.append((acc >> nacc) & 0xFF)
    if nacc:
        pos_bits.append((acc << (8 - nacc)) & 0xFF)

    raw = bytearray()
    prev = 0
    for off, ln, _p in refs:
        raw += data[prev:off]
        prev = off + ln
    raw += data[prev:]

    out = bytearray(MAGIC)
    for v in (D, len(refs), len(data), len(meta), pbits):
        _wv(out, v)
    out.append(0)                       # xor_key = 0 (без XOR)
    out += meta + pos_bits + raw
    return bytes(out)


def encode(data: bytes, pi: bytes, refs=None, min_bytes: int = 3,
           xor_keys: int = 1) -> bytes:
    """Кодирует; при xor_keys>1 пробует ключи 0..xor_keys-1 и берёт лучший."""
    idx = _index3(pi)
    if refs is None:
        refs = find_refs_bytes(data, pi, index=idx, min_bytes=min_bytes)
    best_blob = None
    for key in range(max(1, xor_keys)):
        if key == 0:
            d, r = data, refs
        else:
            d = bytes(b ^ key for b in data)
            r = find_refs_bytes(d, pi, index=idx, min_bytes=min_bytes)
        blob = _set_key(bytearray(encode_refs(d, pi, r)), key)
        if best_blob is None or len(blob) < len(best_blob):
            best_blob = blob
    return bytes(best_blob)


def _set_key(blob: bytearray, key: int) -> bytearray:
    """XOR-ключ лежит сразу после 5 varint'ов."""
    p = len(MAGIC)
    for _ in range(5):
        _, p = _rv(blob, p)
    blob[p] = key
    return blob


def decode(blob: bytes, pi: bytes) -> bytes:
    if not blob.startswith(MAGIC):
        raise ValueError("not a PIARC v6b archive")
    p = len(MAGIC)
    D, p = _rv(blob, p)
    n_refs, p = _rv(blob, p)
    orig_len, p = _rv(blob, p)
    meta_len, p = _rv(blob, p)
    pbits, p = _rv(blob, p)
    xor_key = blob[p]
    p += 1
    if D != len(pi):
        raise ValueError(f"π mismatch: archive D={D}, given {len(pi)}")

    meta = blob[p:p + meta_len]
    p += meta_len
    dec = RangeDecoder(meta)
    m_gap, m_len = UIntModel(), UIntModel()
    pairs = []
    for _ in range(n_refs):
        gap = decode_uint(dec, m_gap)
        ln = decode_uint(dec, m_len)
        pairs.append((gap, ln))
    tail = decode_uint(dec, m_gap)

    plen = (n_refs * pbits + 7) // 8
    posblob = blob[p:p + plen]
    p += plen
    positions = []
    acc = nacc = bi = 0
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
        out += pi[pos:pos + ln]
    out += raw[rp:rp + tail]
    if len(out) != orig_len:
        raise ValueError(f"length mismatch {len(out)} != {orig_len}")
    if xor_key:
        out = bytearray(b ^ xor_key for b in out)
    return bytes(out)
