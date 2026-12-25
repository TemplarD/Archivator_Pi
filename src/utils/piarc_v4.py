"""
Binary PIARC v4 — последовательный поток операций (полностью декодируемый).

Отличия от v3 (v3 не декодировался: не хранился data_offset, RUN терял длину):
  • Операции идут В ПОРЯДКЕ данных → смещения восстанавливаются неявно.
  • 0x00 RAW:  varint(len) + len байт
  • 0x01 PI:   varint(pi_pos) + u8(nbytes)   — копия nbytes байт из π (hex-цифры)

Заголовок:
  b'PIAR' | version=4 (u8) | flags (u8) | pi_precision (u64) | n_files (u32)

Файл:
  name_len (u8) | name | orig_size (u64) | n_ops (u32) | ops...

Функции:
  write_piarc_v4(path, files, pi_precision)   — записать
  read_piarc_v4(path)                          — прочитать структуру
  decode_piarc_v4(path, pi_digits)             — восстановить данные
  encode_pi_file(data, pi_digits, min_match_hex=4) — π-поиск + упаковка в v4

Позиции и длины — varint (LEB128). Для D=1e6 позиция = 3 Б (20 бит);
плотнее (2.49 Б) можно только арифметическим кодированием потока позиций —
это следующий шаг (см. docs/AUDIT_REPORT).
"""
from __future__ import annotations

import struct
from collections import defaultdict

MAGIC = b"PIARV4"
VERSION = 4


def _wvar(val: int) -> bytes:
    out = bytearray()
    val = int(val)
    while val >= 0x80:
        out.append((val & 0x7F) | 0x80)
        val >>= 7
    out.append(val & 0xFF)
    return bytes(out)


def _rvar(buf: bytes, pos: int):
    shift = 0
    result = 0
    while True:
        b = buf[pos]
        pos += 1
        result |= (b & 0x7F) << shift
        if not (b & 0x80):
            break
        shift += 7
    return result, pos


# --------------------------------------------------------------------------
# поиск
# --------------------------------------------------------------------------
def build_index(pi: str, k: int = 4):
    idx = defaultdict(list)
    for i in range(len(pi) - k + 1):
        idx[pi[i:i + k]].append(i)
    return idx


def pi_stretches(data: bytes, pi: str, idx=None, min_match_hex: int = 4):
    """Greedy longest-match data.hex() в π (все вхождения, без ложных матчей).

    Возвращает список (data_offset_bytes, pi_pos, length_hex) — длина hex чётная
    (нечётный хвост отбрасываем: 5 hex → 4 hex = 2 байта).
    """
    if idx is None:
        idx = build_index(pi, 4)
    dh = data.hex()
    n = len(dh)
    out = []
    i = 0
    while i + 4 <= n:
        positions = idx.get(dh[i:i + 4])
        if not positions:
            i += 2
            continue
        best_len, best_pos = 0, None
        for p in positions:
            l = 4
            while i + l < n and p + l < len(pi) and dh[i + l] == pi[p + l] and l < 32:
                l += 1
            if l > best_len or (l == best_len and best_pos is not None and p < best_pos):
                best_len, best_pos = l, p
        best_len -= best_len % 2          # выравнивание по байту
        if best_len >= min_match_hex and best_len >= 4:
            out.append((i // 2, best_pos, best_len))
            i += best_len
        else:
            i += 2
    return out, dh


def encode_pi_file(data: bytes, pi: str, idx=None, min_match_hex: int = 4):
    """Собирает последовательность операций (RAW/PI) и считает её размер."""
    stretches, dh = pi_stretches(data, pi, idx, min_match_hex)
    ops = []
    pos = 0  # текущее смещение в данных (байты)
    for (doff, pi_pos, length_hex) in stretches:
        nbytes = length_hex // 2
        if doff < pos:  # перекрытие — пропускаем
            continue
        if doff > pos:
            ops.append(("RAW", data[pos:doff]))
        ops.append(("PI", pi_pos, nbytes))
        pos = doff + nbytes
    if pos < len(data):
        ops.append(("RAW", data[pos:]))
    return ops


def ops_size(ops) -> int:
    size = 0
    for op in ops:
        if op[0] == "RAW":
            size += 1 + len(_wvar(len(op[1]))) + len(op[1])
        else:
            size += 1 + len(_wvar(op[1])) + 1
    return size


# --------------------------------------------------------------------------
# запись / чтение
# --------------------------------------------------------------------------
def write_piarc_v4(path, files, pi_precision: int, flags: int = 0):
    """files: list of dict(name, data, ops)"""
    with open(path, "wb") as f:
        f.write(MAGIC)
        f.write(struct.pack("<BB", VERSION, flags))
        f.write(struct.pack("<Q", pi_precision))
        f.write(struct.pack("<I", len(files)))
        for fobj in files:
            name = fobj["name"].encode("utf-8")
            f.write(struct.pack("<B", len(name)))
            f.write(name)
            f.write(struct.pack("<Q", fobj["orig_size"]))
            ops = fobj["ops"]
            f.write(struct.pack("<I", len(ops)))
            for op in ops:
                if op[0] == "RAW":
                    f.write(b"\x00")
                    f.write(_wvar(len(op[1])))
                    f.write(op[1])
                else:
                    # упакованная ссылка: (pi_pos << 4) | (nbytes - 1)   [nbytes 1..16]
                    f.write(b"\x01")
                    f.write(_wvar((op[1] << 4) | (op[2] - 1)))


def read_piarc_v4(path):
    buf = open(path, "rb").read()
    if buf[:6] != MAGIC:
        raise ValueError("bad magic")
    pos = 6
    version, flags = struct.unpack_from("<BB", buf, pos); pos += 2
    (pi_precision,) = struct.unpack_from("<Q", buf, pos); pos += 8
    (n_files,) = struct.unpack_from("<I", buf, pos); pos += 4
    files = []
    for _ in range(n_files):
        (name_len,) = struct.unpack_from("<B", buf, pos); pos += 1
        name = buf[pos:pos + name_len].decode("utf-8"); pos += name_len
        (orig_size,) = struct.unpack_from("<Q", buf, pos); pos += 8
        (n_ops,) = struct.unpack_from("<I", buf, pos); pos += 4
        ops = []
        for _ in range(n_ops):
            tag = buf[pos]; pos += 1
            if tag == 0:
                ln, pos = _rvar(buf, pos)
                ops.append(("RAW", buf[pos:pos + ln])); pos += ln
            elif tag == 1:
                v, pos = _rvar(buf, pos)
                ops.append(("PI", v >> 4, (v & 0xF) + 1))
            else:
                raise ValueError(f"unknown tag {tag}")
        files.append({"name": name, "orig_size": orig_size, "ops": ops})
    return {"version": version, "flags": flags,
            "pi_precision": pi_precision, "files": files}


def decode_piarc_v4(path, pi_digits: str):
    """Возвращает список dict(name, data)."""
    arc = read_piarc_v4(path)
    out = []
    for fobj in arc["files"]:
        data = bytearray()
        for op in fobj["ops"]:
            if op[0] == "RAW":
                data += op[1]
            else:
                _, pi_pos, nb = op
                hexs = pi_digits[pi_pos:pi_pos + 2 * nb]
                data += bytes.fromhex(hexs)
        out.append({"name": fobj["name"], "data": bytes(data),
                    "orig_size": fobj["orig_size"]})
    return out, arc
