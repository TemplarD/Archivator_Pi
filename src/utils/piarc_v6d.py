"""PIARC v6d — v6c + дедупликация позиций ссылок.

Профилирование (`docs/research/_profile_archive.py`) показало: в v6c позиции занимают
98.7 % архива long_repeat, и при этом 4999 ссылок указывают на ОДНУ И ТУ ЖЕ позицию π
(233752, все матчи по 4 байта). У text_utf8 — 809 ссылок и 2 уникальные позиции,
у text_repeated — 1000 ссылок и 3 позиции.

v6d хранит таблицу уникальных позиций, а для каждой ссылки — индекс в ней
(унарный код с адаптивной моделью; при одной позиции индекс не пишется вовсе).
Тир определяется значением позиции (`p >= near`), поэтому флаг тира тоже не нужен.

Формат:
    magic 'PIAR6D\\0'
    varint K, D, near, n_refs, orig_len
    byte   tf_kind, tf_param, const_id, flags   (bit0 = dedup)
    [dedup] varint n_uniq + бит-пакет n_uniq значений по full_bits
    varint meta_len
    meta   range-coded: (gap, len) × n_refs + tail_gap, между ними индекс (унарный)
    [не dedup] бит-пакет (tier-бит + позиция) × n_refs
    raw    литералы
"""
from __future__ import annotations

import math
from collections import Counter

from .piarc_v6c import (BitReader, BitWriter, _rv, _wv, inverse_transform)
from .range_coder import (RangeDecoder, RangeEncoder, UIntModel,
                          decode_uint, encode_uint)

MAGIC = b"PIAR6D\x00"


def encode_refs(data: bytes, dicts, refs, near: int, tf_kind: int = 0,
                tf_param: int = 0, const_id: int = 0,
                dedup: bool = True) -> bytes:
    D = len(dicts[0])
    K = len(dicts)
    n_dicts = K
    full_bits = max(1, math.ceil(math.log2(D)))
    near_bits = max(1, math.ceil(math.log2(near)))
    dbid = max(1, math.ceil(math.log2(n_dicts))) if n_dicts > 1 else 0
    tiered = near < D

    # таблица уникальных позиций (часто встречающиеся — первыми: индекс 0 дешевле)
    cnt = Counter(p for _o, _l, _d, p in refs)
    uniq = [p for p, _c in cnt.most_common()]
    use_dedup = dedup and len(refs) > 0 and len(uniq) < len(refs) * 0.75
    if use_dedup:
        idx_of = {p: i for i, p in enumerate(uniq)}
    n_uniq = len(uniq) if use_dedup else 0

    # --- meta: gap, len и (если dedup) индекс позиции
    enc = RangeEncoder()
    m_gap, m_len = UIntModel(), UIntModel()
    probs_idx = [1024] * max(1, n_uniq - 1)
    prev = 0
    for off, ln, _did, p in refs:
        encode_uint(enc, m_gap, off - prev)
        encode_uint(enc, m_len, ln)
        if use_dedup and n_uniq > 1:
            idx = idx_of[p]
            for j in range(idx):
                enc.encode_bit(probs_idx, j, 1)
            if idx < n_uniq - 1:
                enc.encode_bit(probs_idx, idx, 0)
        prev = off + ln
    encode_uint(enc, m_gap, len(data) - prev)
    meta = enc.finish()

    # --- LZ-вариант меты: поток троек (gap, len, idx) сжимается мини-LZ
    lz = None
    if use_dedup and len(refs) >= 16 and n_uniq <= 256:
        st = bytearray()
        prev2 = 0
        ok = True
        for off, ln, _did, pp in refs:
            gap = off - prev2
            if gap > 255 or ln > 255:
                ok = False
                break
            st += bytes((gap, ln, idx_of[pp]))
            prev2 = off + ln
        if ok and len(st) >= 32:
            from .meta_lz import lz_compress
            payload = lz_compress(bytes(st))
            if len(payload) + 4 < len(meta):
                lz = (len(st), payload)

    # --- таблица позиций (если dedup) или бит-пакет позиций по ссылкам
    if use_dedup:
        bw = BitWriter()
        for p in uniq:
            bw.write(p, full_bits)
        posblob = bw.finish()
    else:
        bw = BitWriter()
        for _off, _ln, did, p in refs:
            if dbid:
                bw.write(did, dbid)
            far = p >= near
            if tiered:
                bw.write(1 if far else 0, 1)
            bw.write(p, full_bits if far else near_bits)
        posblob = bw.finish()

    # --- литералы
    raw = bytearray()
    prev = 0
    for off, ln, _d, _p in refs:
        raw += data[prev:off]
        prev = off + ln
    raw += data[prev:]

    out = bytearray(MAGIC)
    for v in (K, D, near, len(refs), len(data)):
        _wv(out, v)
    flags = (1 if use_dedup else 0) | (2 if lz else 0)
    out += bytes((tf_kind & 0xFF, tf_param & 0xFF, const_id & 0xFF, flags))
    if use_dedup:
        _wv(out, n_uniq)
        out += posblob                     # таблица
        if lz:
            _wv(out, lz[0])                # длина потока троек
            _wv(out, len(lz[1]))
            out += lz[1]
        else:
            _wv(out, len(meta))
            out += meta
    else:
        _wv(out, len(meta))
        out += meta
        out += posblob
    out += raw
    return bytes(out)


def decode(blob: bytes, dicts) -> bytes:
    if not blob.startswith(MAGIC):
        raise ValueError("not PIARC v6d")
    p = len(MAGIC)
    K, p = _rv(blob, p)
    D, p = _rv(blob, p)
    near, p = _rv(blob, p)
    n_refs, p = _rv(blob, p)
    orig_len, p = _rv(blob, p)
    tf_kind, tf_param, const_id, flags = blob[p], blob[p + 1], blob[p + 2], blob[p + 3]
    p += 4
    if K != len(dicts) or D != len(dicts[0]):
        raise ValueError("dict mismatch")
    full_bits = max(1, math.ceil(math.log2(D)))
    near_bits = max(1, math.ceil(math.log2(near)))
    dbid = max(1, math.ceil(math.log2(K))) if K > 1 else 0
    tiered = near < D
    dedup = bool(flags & 1)

    uniq = []
    if dedup:
        n_uniq, p = _rv(blob, p)
        tbl_len = (n_uniq * full_bits + 7) // 8
        br = BitReader(blob[p:p + tbl_len])
        uniq = [br.read(full_bits) for _ in range(n_uniq)]
        p += tbl_len

    pairs = []
    tail = 0
    if dedup and (flags & 2):
        stream_len, p = _rv(blob, p)
        meta_len, p = _rv(blob, p)
        payload = blob[p:p + meta_len]
        p += meta_len
        from .meta_lz import lz_decompress
        st = lz_decompress(payload, stream_len)
        pairs = [(st[3 * i], st[3 * i + 1], st[3 * i + 2])
                 for i in range(stream_len // 3)]
        tail = orig_len - sum(g + l for g, l, _i in pairs)
    else:
        meta_len, p = _rv(blob, p)
        meta = blob[p:p + meta_len]
        p += meta_len
        dec = RangeDecoder(meta)
        m_gap, m_len = UIntModel(), UIntModel()
        probs_idx = [1024] * max(1, len(uniq) - 1) if dedup else []
        for _ in range(n_refs):
            gap = decode_uint(dec, m_gap)
            ln = decode_uint(dec, m_len)
            idx = 0
            if dedup and len(uniq) > 1:
                while idx < len(uniq) - 1 and dec.decode_bit(probs_idx, idx):
                    idx += 1
            pairs.append((gap, ln, idx))
        tail = decode_uint(dec, m_gap)

    matched = sum(ln for _g, ln, _i in pairs)
    raw_len = orig_len - matched
    rest = blob[p:len(blob) - raw_len]
    raw = blob[len(blob) - raw_len:]

    out = bytearray()
    rp = 0
    br = BitReader(rest)
    for gap, ln, idx in pairs:
        out += raw[rp:rp + gap]
        rp += gap
        if dedup:
            out += dicts[0][uniq[idx]:uniq[idx] + ln]
        else:
            did = idx                      # в не-dedup режиме здесь id словаря
            if tiered:
                far = br.read(1)
                pos = br.read(full_bits if far else near_bits)
            else:
                pos = br.read(full_bits)
            out += dicts[did][pos:pos + ln]
    out += raw[rp:rp + tail]
    if len(out) != orig_len:
        raise ValueError(f"len mismatch {len(out)} != {orig_len}")
    return inverse_transform(bytes(out), tf_kind, tf_param)


def peek_header(blob: bytes) -> dict:
    p = len(MAGIC)
    h = {}
    for name in ("K", "D", "near", "n_refs", "orig_len"):
        h[name], p = _rv(blob, p)
    h["tf_kind"], h["tf_param"], h["const_id"], h["flags"] = \
        blob[p], blob[p + 1], blob[p + 2], blob[p + 3]
    p += 4
    h["dedup"] = bool(h["flags"] & 1)
    if h["dedup"]:
        h["n_uniq"], p = _rv(blob, p)
    else:
        h["n_uniq"] = 0
    return h
