"""Мини-LZ для потока ссылок (без внешних зависимостей, поверх своего range-coder).

Поток ссылок v6d (тройки gap/len/idx) почти периодичен: у text_utf8 период 6,
у text_repeated — 20, у low_entropy — структура без явного периода. Закодировать его
по-символьно адаптивными моделями стоит 2.7–8 бит на ссылку; LZ сжимает в десятки раз.

Формат: [varint out_len] + range-coded поток токенов:
  бит flag: 0 = литеральный байт (8-битное бинарное дерево с адаптивными вероятностями),
            1 = копия: encode_uint(len - MIN_MATCH) + encode_uint(dist - 1)
"""
from __future__ import annotations

from .range_coder import (RangeDecoder, RangeEncoder, UIntModel,
                          decode_uint, encode_uint)

MIN_MATCH = 4
MAX_MATCH = 273
MAX_CAND = 8


def lz_compress(data: bytes) -> bytes:
    enc = RangeEncoder()
    flag = [1024]
    m_len, m_dist = UIntModel(), UIntModel()
    tree = [1024] * 256
    table: dict[bytes, list[int]] = {}
    n = len(data)
    pos = 0
    while pos < n:
        best_len, best_dist = 0, 0
        if pos + MIN_MATCH <= n:
            for cp in table.get(data[pos:pos + MIN_MATCH], [])[-MAX_CAND:]:
                l = 0
                while (pos + l < n and data[cp + l] == data[pos + l]
                       and l < MAX_MATCH):
                    l += 1
                if l > best_len:
                    best_len, best_dist = l, pos - cp
        if best_len >= MIN_MATCH:
            enc.encode_bit(flag, 0, 1)
            encode_uint(enc, m_len, best_len - MIN_MATCH)
            encode_uint(enc, m_dist, best_dist - 1)
            for k in range(pos, min(pos + best_len, n - MIN_MATCH + 1)):
                table.setdefault(data[k:k + MIN_MATCH], []).append(k)
            pos += best_len
        else:
            enc.encode_bit(flag, 0, 0)
            b = data[pos]
            ctx = 1
            for i in range(7, -1, -1):
                bit = (b >> i) & 1
                enc.encode_bit(tree, ctx, bit)
                ctx = (ctx << 1) | bit
            if pos + MIN_MATCH <= n:
                table.setdefault(data[pos:pos + MIN_MATCH], []).append(pos)
            pos += 1
    return enc.finish()


def lz_decompress(payload: bytes, out_len: int) -> bytes:
    dec = RangeDecoder(payload)
    flag = [1024]
    m_len, m_dist = UIntModel(), UIntModel()
    tree = [1024] * 256
    out = bytearray()
    while len(out) < out_len:
        if dec.decode_bit(flag, 0):
            ln = decode_uint(dec, m_len) + MIN_MATCH
            dist = decode_uint(dec, m_dist) + 1
            start = len(out) - dist
            for k in range(ln):
                out.append(out[start + k])
        else:
            ctx = 1
            for _ in range(8):
                bit = dec.decode_bit(tree, ctx)
                ctx = (ctx << 1) | bit
            out.append(ctx & 0xFF)
    return bytes(out[:out_len])
