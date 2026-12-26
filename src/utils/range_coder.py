"""Бинарный адаптивный range-coder (LZMA-style, 32-бит) для целых чисел.

Используется в PIARC v6 для энтропийного кодирования разрывов и длин ссылок.
Никаких внешних зависимостей, только stdlib.

Модель: 11-битные вероятности (0..2048), адаптация со сдвигом 5.
Целые кодируются «бит-длина унарно + мантисса» (Elias-gamma-подобно).
"""
from __future__ import annotations

TOP = 1 << 24
PROB_BITS = 11
PROB_INIT = 1 << (PROB_BITS - 1)
MOVE_BITS = 5


class RangeEncoder:
    def __init__(self):
        self.low = 0
        self.range = 0xFFFFFFFF
        self.cache = 0
        self.cache_size = 1
        self.out = bytearray()

    def _shift_low(self):
        if self.low < 0xFF000000 or self.low > 0xFFFFFFFF:
            carry = self.low >> 32
            temp = self.cache
            while True:
                self.out.append((temp + carry) & 0xFF)
                temp = 0xFF
                self.cache_size -= 1
                if self.cache_size == 0:
                    break
            self.cache = (self.low >> 24) & 0xFF
        self.cache_size += 1
        self.low = (self.low << 8) & 0xFFFFFFFF

    def encode_bit(self, probs, i, bit):
        p = probs[i]
        bound = (self.range >> PROB_BITS) * p
        if bit == 0:
            self.range = bound
            probs[i] = p + ((2048 - p) >> MOVE_BITS)
        else:
            self.low += bound
            self.range -= bound
            probs[i] = p - (p >> MOVE_BITS)
        while self.range < TOP:
            self.range <<= 8
            self._shift_low()

    def finish(self) -> bytes:
        for _ in range(5):
            self._shift_low()
        return bytes(self.out)


class RangeDecoder:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0
        self.range = 0xFFFFFFFF
        self.code = 0
        for _ in range(5):
            self.code = ((self.code << 8) | self._byte()) & 0xFFFFFFFF

    def _byte(self):
        if self.pos < len(self.data):
            b = self.data[self.pos]
            self.pos += 1
            return b
        return 0

    def decode_bit(self, probs, i):
        p = probs[i]
        bound = (self.range >> PROB_BITS) * p
        if self.code < bound:
            self.range = bound
            probs[i] = p + ((2048 - p) >> MOVE_BITS)
            bit = 0
        else:
            self.code -= bound
            self.range -= bound
            probs[i] = p - (p >> MOVE_BITS)
            bit = 1
        while self.range < TOP:
            self.range <<= 8
            self.code = ((self.code << 8) | self._byte()) & 0xFFFFFFFF
        return bit


class UIntModel:
    """Модель целого неотрицательного числа: унарная бит-длина + мантисса."""

    def __init__(self, max_bits=24):
        self.max_bits = max_bits
        self.unary = [PROB_INIT] * (max_bits + 1)
        self.mant = [PROB_INIT] * max_bits


def encode_uint(enc: RangeEncoder, model: UIntModel, v: int):
    if v < 0:
        raise ValueError("negative")
    nb = v.bit_length()
    if nb > model.max_bits:
        raise ValueError("too large")
    for i in range(nb):
        enc.encode_bit(model.unary, i, 1)
    enc.encode_bit(model.unary, nb, 0)
    for j in range(nb - 2, -1, -1):
        enc.encode_bit(model.mant, j, (v >> j) & 1)


def decode_uint(dec: RangeDecoder, model: UIntModel) -> int:
    nb = 0
    while dec.decode_bit(model.unary, nb) == 1:
        nb += 1
    if nb == 0:
        return 0
    v = 1
    for j in range(nb - 2, -1, -1):
        v = (v << 1) | dec.decode_bit(model.mant, j)
    return v
