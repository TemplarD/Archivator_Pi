"""
PIARC v5 — битовая упаковка: позиции по log2(D) бит, длины по 4 бита,
разрывы (gap) — varint, ненайденное — одним RAW-блоком. Полный декодер.

Отличие от v4: там каждая ссылка = тег(1B) + varint(pos<<4|len) = 3.7–4.3 B.
Здесь ссылка = ceil(log2(D)) бит (2.5 B для D=1e6) + 4 бита + gap varint.

Операции:
  encode_v5(data, pi, idx) -> list of refs [(gap_bytes, pi_pos, nbytes), ...], raw_blob
  write_v5(path, files, pi_precision) ; read_v5(path) ; decode_v5(path, pi_digits)
"""
from __future__ import annotations

import math
import struct
from collections import defaultdict

MAGIC = b"PIARV5"


# ---------------------------------------------------------------- битовый поток
class BitWriter:
    def __init__(self):
        self.buf = bytearray()
        self.acc = 0
        self.nbits = 0

    def put(self, val: int, bits: int):
        self.acc = (self.acc << bits) | (val & ((1 << bits) - 1))
        self.nbits += bits
        while self.nbits >= 8:
            self.nbits -= 8
            self.buf.append((self.acc >> self.nbits) & 0xFF)

    def finish(self) -> bytes:
        if self.nbits:
            self.buf.append((self.acc << (8 - self.nbits)) & 0xFF)
        return bytes(self.buf)


class BitReader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0          # битовая позиция
        self.total = len(data) * 8

    def get(self, bits: int) -> int:
        val = 0
        for _ in range(bits):
            if self.pos >= self.total:
                return val << 0
            byte = self.data[self.pos >> 3]
            bit = (byte >> (7 - (self.pos & 7))) & 1
            val = (val << 1) | bit
            self.pos += 1
        return val

    def align(self):
        self.pos = (self.pos + 7) & ~7

    def left_bytes(self) -> bytes:
        self.align()
        return self.data[self.pos >> 3:]


def _wvar(v: int) -> bytes:
    out = bytearray()
    while v >= 0x80:
        out.append((v & 0x7F) | 0x80)
        v >>= 7
    out.append(v & 0xFF)
    return bytes(out)


def _rvar(buf, pos):
    shift = 0
    res = 0
    while True:
        b = buf[pos]; pos += 1
        res |= (b & 0x7F) << shift
        if not (b & 0x80):
            return res, pos
        shift += 7


# ---------------------------------------------------------------- поиск
def build_index(pi: str, k: int = 4):
    idx = defaultdict(list)
    for i in range(len(pi) - k + 1):
        idx[pi[i:i + k]].append(i)
    return idx


def find_refs(data: bytes, pi: str, idx, C_bytes: float, min_match_hex: int = 4):
    """Greedy longest-match + фильтр по реальной выгоде.

    Выгода ссылки = b − C − 0.5 (4 бита длины) − varint(gap) байт.
    Ссылки, которые не окупаются, не берём (их байты уходят в RAW).
    """
    dh = data.hex()
    n = len(dh)
    refs = []
    gaps = []
    pos = 0
    i = 0
    while i + 4 <= n:
        ps = idx.get(dh[i:i + 4])
        best = 0
        best_pos = 0
        if ps:
            for p in ps:
                l = 4
                while i + l < n and p + l < len(pi) and dh[i + l] == pi[p + l] and l < 32:
                    l += 1
                if l > best:
                    best, best_pos = l, p
        best -= best % 2
        b = best // 2
        byte_off = i // 2
        gap = byte_off - pos
        gap_cost = (len(_wvar(gap)) + 0.125) if gap > 0 else 0.125
        if best >= min_match_hex and best >= 4 and b > C_bytes + 0.375 + gap_cost:
            gaps.append(gap)
            refs.append((best_pos, b))
            pos = byte_off + b
            i += best
        else:
            i += 2
    tail_gap = len(data) - pos
    gaps.append(tail_gap)      # gaps всегда длины len(refs)+1
    return refs, gaps, tail_gap


def _pack_bits(vals, bits):
    w = BitWriter()
    for v in vals:
        w.put(v, bits)
    return w.finish()


def write_v5(path, files, pi_precision: int, flags: int = 0):
    """files: list of dict(name, orig_size, refs, gaps, tail_gap, raw_blob)

    Упаковка: позиции — pos_bits бит; длины — 3 бита (1..8 байт);
    разрывы — 1 бит «есть ли разрыв» + varint только для ненулевых.
    """
    with open(path, "wb") as f:
        f.write(MAGIC)
        f.write(struct.pack("<BB", 5, flags))
        f.write(struct.pack("<Q", pi_precision))
        f.write(struct.pack("<I", len(files)))
        pos_bits = max(1, math.ceil(math.log2(max(pi_precision, 2))))
        for fo in files:
            nm = fo["name"].encode()
            f.write(struct.pack("<B", len(nm))); f.write(nm)
            f.write(struct.pack("<Q", fo["orig_size"]))
            refs = fo["refs"]; gaps = fo["gaps"]
            f.write(struct.pack("<I", len(refs)))
            f.write(struct.pack("<B", pos_bits))
            # поток позиций
            pb = _pack_bits([r[0] for r in refs], pos_bits)
            f.write(struct.pack("<I", len(pb))); f.write(pb)
            # поток длин (3 бита, 1..8 байт)
            lb = _pack_bits([min(r[1], 8) - 1 for r in refs], 3)
            f.write(struct.pack("<I", len(lb))); f.write(lb)
            # разрывы: бит-флаги + varint'ы ненулевых
            fw = BitWriter()
            nz = bytearray()
            for g in gaps:
                fw.put(1 if g else 0, 1)
                if g:
                    nz += _wvar(g)
            fb = fw.finish()
            f.write(struct.pack("<I", len(fb))); f.write(fb)
            f.write(struct.pack("<I", len(nz))); f.write(nz)
            # RAW
            raw = fo["raw_blob"]
            f.write(struct.pack("<I", len(raw))); f.write(raw)


def read_v5(path):
    buf = open(path, "rb").read()
    if buf[:6] != MAGIC:
        raise ValueError("bad magic")
    p = 6
    ver, flags = struct.unpack_from("<BB", buf, p); p += 2
    (pi_precision,) = struct.unpack_from("<Q", buf, p); p += 8
    (nf,) = struct.unpack_from("<I", buf, p); p += 4
    files = []
    for _ in range(nf):
        (nl,) = struct.unpack_from("<B", buf, p); p += 1
        name = buf[p:p + nl].decode(); p += nl
        (orig,) = struct.unpack_from("<Q", buf, p); p += 8
        (nrefs,) = struct.unpack_from("<I", buf, p); p += 4
        (pos_bits,) = struct.unpack_from("<B", buf, p); p += 1
        (lpb,) = struct.unpack_from("<I", buf, p); p += 4
        pb = buf[p:p + lpb]; p += lpb
        (llb,) = struct.unpack_from("<I", buf, p); p += 4
        lb = buf[p:p + llb]; p += llb
        (lfb,) = struct.unpack_from("<I", buf, p); p += 4
        fb = buf[p:p + lfb]; p += lfb
        (lnz,) = struct.unpack_from("<I", buf, p); p += 4
        nz = buf[p:p + lnz]; p += lnz
        (lrw,) = struct.unpack_from("<I", buf, p); p += 4
        raw = buf[p:p + lrw]; p += lrw

        rb = BitReader(pb); positions = [rb.get(pos_bits) for _ in range(nrefs)]
        rlb = BitReader(lb); lengths = [rlb.get(3) + 1 for _ in range(nrefs)]
        fbr = BitReader(fb)
        gaps = []
        gp = 0
        for _ in range(nrefs + 1):
            if fbr.get(1):
                v, gp = _rvar(nz, gp)
                gaps.append(v)
            else:
                gaps.append(0)

        files.append({"name": name, "orig_size": orig, "positions": positions,
                      "lengths": lengths, "gaps": gaps, "raw": raw})
    return {"version": ver, "flags": flags, "pi_precision": pi_precision,
            "files": files}


def decode_v5(path, pi_digits: str):
    arc = read_v5(path)
    out = []
    for fo in arc["files"]:
        data = bytearray()
        raw = fo["raw"]; rp = 0
        gaps = fo["gaps"]
        for i, (pos, ln) in enumerate(zip(fo["positions"], fo["lengths"])):
            gap = gaps[i]
            if gap:
                data += raw[rp:rp + gap]; rp += gap
            data += bytes.fromhex(pi_digits[pos:pos + 2 * ln])
        gap = gaps[-1]
        if gap:
            data += raw[rp:rp + gap]; rp += gap
        out.append({"name": fo["name"], "data": bytes(data),
                    "orig_size": fo["orig_size"]})
    return out, arc
