"""PIARC v6c — расширения v6b: семейство преобразований, K словарей-констант,
ступенчатые позиции (near/far), выбор ссылок по цене.

Новое против v6b:
  • трансформация данных перед матчингом: XOR / ADD / ROT (перебор) — параметр 1 байт;
  • K словарей (π, 2π, π/2, π², √2, e, φ, log2) — индекс словаря log2(K) бит;
  • «ступенчатые» позиции: near-тир (первые D_near байт, дешевле на log2(D/D_near) бит)
    и far-тир (до D байт) — дорогие позиции берём только под длинные матчи;
  • жадный выбор ссылки по цене: принимаем, если 8*b > cost_bits + FRAMING_BITS.

Формат:
    b'PIAR6C\\x00'
    varint K, D, D_near, n_refs, orig_len, meta_len
    byte tf_kind (0 none, 1 xor, 2 add, 3 rot), byte tf_param
    meta (range-coded (gap, len) × n_refs + tail)
    positions: на ссылку: dict_id (dbid бит) + far_flag (1 бит) + (near_bits|full_bits)
    raw
"""
from __future__ import annotations

import math
from collections import defaultdict

from .range_coder import (RangeEncoder, RangeDecoder, UIntModel,
                          encode_uint, decode_uint)

MAGIC = b"PIAR6C\x00"
FRAMING_BITS = 4
MAX_MATCH = 64

TF_KINDS = {"none": 0, "xor": 1, "add": 2, "rot": 3, "mul": 4}


# ------------------------------------------------------------------ биты
class BitWriter:
    def __init__(self):
        self.buf = bytearray()
        self.acc = 0
        self.n = 0

    def write(self, v: int, bits: int):
        self.acc = (self.acc << bits) | v
        self.n += bits
        while self.n >= 8:
            self.n -= 8
            self.buf.append((self.acc >> self.n) & 0xFF)
        return self

    def finish(self) -> bytes:
        if self.n:
            self.buf.append((self.acc << (8 - self.n)) & 0xFF)
            self.n = 0
            self.acc = 0
        return bytes(self.buf)


class BitReader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0
        self.acc = 0
        self.n = 0

    def read(self, bits: int) -> int:
        while self.n < bits:
            b = self.data[self.pos] if self.pos < len(self.data) else 0
            self.pos += 1
            self.acc = (self.acc << 8) | b
            self.n += 8
        self.n -= bits
        v = (self.acc >> self.n) & ((1 << bits) - 1)
        self.acc &= (1 << self.n) - 1
        return v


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


# ------------------------------------------------------------------ трансформации
_TF_TABLES: dict[tuple[int, int], bytes] = {}


def _tf_table(kind: int, param: int) -> bytes:
    """256-байтная таблица перестановки (кэш) — bytes.translate работает на C."""
    key = (kind, param)
    tab = _TF_TABLES.get(key)
    if tab is None:
        if kind == 1:
            tab = bytes(b ^ param for b in range(256))
        elif kind == 2:
            tab = bytes((b + param) & 0xFF for b in range(256))
        else:
            r = param & 7
            tab = bytes(b if r == 0 else (((b << r) | (b >> (8 - r))) & 0xFF)
                        for b in range(256))
        _TF_TABLES[key] = tab
    return tab


def _mul(data: bytes, m: int) -> bytes:
    """Умножение блока как числа (big-endian u64) на нечётное m по модулю 2^64.

    Биекция: нечётное m имеет обратный элемент mod 2^64, поэтому трансформация обратима.
    Хвост (< 8 байт) не трогаем — декодер знает длину файла.
    """
    import numpy as np

    m &= 0xFFFFFFFFFFFFFFFF
    n = (len(data) // 8) * 8
    if n == 0 or m == 1:
        return data
    a = np.frombuffer(data[:n], dtype=">u8")
    b = (a * np.uint64(m)).astype(">u8").tobytes()
    return b + data[n:]


def transform(data: bytes, kind: int, param: int) -> bytes:
    if kind == 0:
        return data
    if kind == 4:
        return _mul(data, param)
    if kind not in (1, 2, 3):
        raise ValueError(kind)
    return data.translate(_tf_table(kind, param))


def inverse_transform(data: bytes, kind: int, param: int) -> bytes:
    if kind == 0:
        return data
    if kind == 1:                       # xor — сам себе обратный
        return data.translate(_tf_table(1, param))
    if kind == 2:                       # add: обратный = add(-param)
        return data.translate(_tf_table(2, (-param) & 0xFF))
    if kind == 3:
        r = param & 7
        return data.translate(_tf_table(3, (8 - r) & 7))
    if kind == 4:                       # mul: обратный = умножение на обратный элемент
        m = param & 0xFFFFFFFFFFFFFFFF
        if m % 2 == 0:
            raise ValueError("mul: параметр должен быть нечётным")
        return _mul(data, pow(m, -1, 1 << 64))
    raise ValueError(kind)


def index3(d: bytes):
    idx = defaultdict(list)
    for i in range(len(d) - 2):
        idx[(d[i] << 16) | (d[i + 1] << 8) | d[i + 2]].append(i)
    return idx


def _cost_bits(k_idx: int, far: bool, n_dicts: int, near_bits: int, full_bits: int,
               tiered: bool = True):
    dbid = max(1, math.ceil(math.log2(n_dicts))) if n_dicts > 1 else 0
    return dbid + (1 if tiered else 0) + (full_bits if far else near_bits)


def find_refs(data: bytes, dicts, idxs, near: int, max_match: int = MAX_MATCH):
    """Жадный отбор ссылок по цене: (off, b, dict_id, pos)."""
    n = len(data)
    n_dicts = len(dicts)
    full_bits = max(1, math.ceil(math.log2(len(dicts[0]))))
    near_bits = max(1, math.ceil(math.log2(near)))
    tiered = near < len(dicts[0])
    refs = []
    i = 0
    while i + 3 <= n:
        key = (data[i] << 16) | (data[i + 1] << 8) | data[i + 2]
        best = None                 # (gain, b, did, pos)
        for did in range(n_dicts):
            ps = idxs[did].get(key)
            if not ps:
                continue
            d = dicts[did]
            for p in ps:
                l = 3
                while (i + l < n and p + l < len(d) and data[i + l] == d[p + l]
                       and l < max_match):
                    l += 1
                if l < 3:
                    continue
                far = p >= near
                cost = _cost_bits(did, far, n_dicts, near_bits, full_bits, tiered)
                gain = 8 * l - cost - FRAMING_BITS
                if best is None or gain > best[0]:
                    best = (gain, l, did, p)
        if best and best[0] > 0:
            _, l, did, p = best
            refs.append((i, l, did, p))
            i += l
        else:
            i += 1
    return refs


def encode_refs(data: bytes, dicts, refs, near: int,
                tf_kind: int = 0, tf_param: int = 0,
                const_id: int = 0) -> bytes:
    D = len(dicts[0])
    n_dicts = len(dicts)
    full_bits = max(1, math.ceil(math.log2(D)))
    near_bits = max(1, math.ceil(math.log2(near)))
    dbid = max(1, math.ceil(math.log2(n_dicts))) if n_dicts > 1 else 0

    enc = RangeEncoder()
    m_gap, m_len = UIntModel(), UIntModel()
    prev = 0
    for off, ln, _did, _p in refs:
        encode_uint(enc, m_gap, off - prev)
        encode_uint(enc, m_len, ln)
        prev = off + ln
    encode_uint(enc, m_gap, len(data) - prev)
    meta = enc.finish()

    bw = BitWriter()
    tiered = near < D
    for _off, _ln, did, p in refs:
        if dbid:
            bw.write(did, dbid)
        far = p >= near
        if tiered:
            bw.write(1 if far else 0, 1)
        bw.write(p, full_bits if far else near_bits)
    posblob = bw.finish()

    raw = bytearray()
    prev = 0
    for off, ln, _d, _p in refs:
        raw += data[prev:off]
        prev = off + ln
    raw += data[prev:]

    out = bytearray(MAGIC)
    for v in (n_dicts, D, near, len(refs), len(data), len(meta)):
        _wv(out, v)
    out.append(tf_kind)
    out.append(tf_param)
    out.append(const_id & 0xFF)
    out += meta + posblob + raw
    return bytes(out)


def encode(data: bytes, dicts, near: int | None = None,
           tf_kind: int = 0, tf_param: int = 0,
           max_match: int = MAX_MATCH) -> bytes:
    if near is None:
        near = max(1, len(dicts[0]) // 8)
    d = transform(data, tf_kind, tf_param)
    idxs = [index3(x) for x in dicts]
    refs = find_refs(d, dicts, idxs, near, max_match=max_match)
    return encode_refs(d, dicts, refs, near, tf_kind, tf_param)


def peek_header(blob: bytes) -> dict:
    """Разбор заголовка v6c без декодирования данных."""
    if not blob.startswith(MAGIC):
        raise ValueError("not PIARC v6c")
    p = len(MAGIC)
    vals = []
    for _ in range(6):
        v, p = _rv(blob, p)
        vals.append(v)
    K, D, near, n_refs, orig_len, meta_len = vals
    return {"K": K, "D": D, "near": near, "n_refs": n_refs,
            "orig_len": orig_len, "meta_len": meta_len,
            "tf_kind": blob[p], "tf_param": blob[p + 1],
            "const_id": blob[p + 2]}


def decode(blob: bytes, dicts) -> bytes:
    if not blob.startswith(MAGIC):
        raise ValueError("not PIARC v6c")
    p = len(MAGIC)
    K, p = _rv(blob, p)
    D, p = _rv(blob, p)
    near, p = _rv(blob, p)
    n_refs, p = _rv(blob, p)
    orig_len, p = _rv(blob, p)
    meta_len, p = _rv(blob, p)
    tf_kind = blob[p]
    tf_param = blob[p + 1]
    const_id = blob[p + 2]
    p += 3
    if K != len(dicts) or D != len(dicts[0]):
        raise ValueError("dict mismatch")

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

    full_bits = max(1, math.ceil(math.log2(D)))
    near_bits = max(1, math.ceil(math.log2(near)))
    dbid = max(1, math.ceil(math.log2(K))) if K > 1 else 0

    # длина блока позиций
    total_bits = 0
    for _ in range(n_refs):
        pass
    # распакуем потоком: длина неизвестна заранее -> читаем из оставшегося,
    # поэтому posblob = оставшиеся байты минус raw (raw = orig_len - Σlen)
    matched = sum(ln for _g, ln in pairs)
    raw_len = orig_len - matched
    pos_len = len(blob) - p - raw_len
    posblob = blob[p:p + pos_len]
    p += pos_len
    raw = blob[p:]

    br = BitReader(posblob)
    out = bytearray()
    rp = 0
    for (gap, ln) in pairs:
        out += raw[rp:rp + gap]
        rp += gap
        did = br.read(dbid) if dbid else 0
        if near < D:
            far = br.read(1)
            pos = br.read(full_bits if far else near_bits)
        else:
            pos = br.read(full_bits)
        out += dicts[did][pos:pos + ln]
    out += raw[rp:rp + tail]
    if len(out) != orig_len:
        raise ValueError(f"len mismatch {len(out)} != {orig_len}")
    return inverse_transform(bytes(out), tf_kind, tf_param)
