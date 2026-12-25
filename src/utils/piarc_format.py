"""
Binary PIARC v3.1 — uint16 позиции + varint length + run encoding.

Layout per found-block:
  0x80: RUN → u16 start_pi | u16 count | u8 step (5B → покрывает count*2 data bytes)
  0x40: SINGLE uint16 → pos:u16 | length:u8 hex (3B → покрывает 1-127 hex)
  0x20: SINGLE uint32 → pos:u32 | length:u8 hex (5B → π > 64K hex positions)
  0x00: backup → varint(backup_len) + backup_bytes

Position: uint16 если π < 32K hex positions, иначе uint32 (auto).
Length: u8 (hex chars count, max 255 → 127 bytes).

Источник: philipl/pifs (variable runs + arithmetic coding)
  - https://github.com/philipl/pifs
  - https://docs.rs/crate/pi-compression
"""
import struct

PIAR_MAGIC = b'PIAR'
PIAR_VERSION = 3.1


def _wvar(val):
    """Variable-length unsigned int encoding (LEB128)."""
    out = bytearray()
    val = int(val)
    while val >= 0x80:
        out.append((val & 0x7F) | 0x80)
        val >>= 7
    out.append(val & 0xFF)
    return bytes(out)


def _rvar(f):
    shift = 0; result = 0
    while True:
        b = f.read(1)[0]
        result |= (b & 0x7F) << shift
        if not (b & 0x80): break
        shift += 7
    return result


def detect_runs(positions):
    """Группируем позиции в π-runs (шаг step, count>=3)."""
    positions = sorted(positions, key=lambda x: x[0])
    runs, singles = [], []
    used = set()
    for i in range(len(positions)):
        if i in used:
            continue
        chain = [positions[i]]; used.add(i)
        for j in range(i + 1, len(positions)):
            if j in used:
                continue
            if positions[j][1] == chain[-1][2]:
                chain.append(positions[j])
                used.add(j)
        if len(chain) >= 3:
            step = chain[1][1] - chain[0][1]
            runs.append((chain[0][1], len(chain), step))
        else:
            singles.extend((c[0], c[1], c[2], c[3]) for c in chain)
    return runs, singles


def write_piarc_v3(out_path, files, flags=0, pi_precision=0):
    with open(out_path, "wb") as f:
        f.write(PIAR_MAGIC)
        f.write(struct.pack("<B", int(PIAR_VERSION * 10)))
        f.write(struct.pack("<B", flags))
        f.write(struct.pack("<Q", pi_precision))
        f.write(struct.pack("<I", len(files)))
        for fobj in files:
            name_b = fobj["name"].encode("utf-8")
            if len(name_b) < 256:
                f.write(struct.pack("<B", len(name_b)))
            else:
                f.write(struct.pack("<I", len(name_b)))
            f.write(name_b)
            f.write(struct.pack("<Q", fobj["orig_size"]))
            f.write(struct.pack("<B", fobj["xor_key"]))
            blocks = fobj["blocks"]
            found_positions = []
            backup_blocks = []
            for b in blocks:
                if b.get("start_pos") is not None:
                    found_positions.append((b.get("data_offset", 0),
                                            b["start_pos"], b["end_pos"],
                                            b.get("length_hex", b["end_pos"] - b["start_pos"])))
                else:
                    backup_blocks.append(b)
            runs, singles = detect_runs(found_positions)
            use_u32 = pi_precision > 0xFFFFFFFF
            n_total = len(runs) + len(singles) + len(backup_blocks)
            f.write(struct.pack("<I", n_total))
            for (start_pi, count, step) in runs:
                flag = 0x80 if not use_u32 else 0x82
                f.write(struct.pack("<B", flag))
                if not use_u32:
                    f.write(struct.pack("<HHB", start_pi, count, step))
                else:
                    f.write(struct.pack("<IHB", start_pi, count, step))
            for (_, start, end, length_hex) in singles:
                flag = 0x40 if not use_u32 else 0x20
                f.write(struct.pack("<B", flag))
                if not use_u32:
                    f.write(struct.pack("<HB", start, min(length_hex, 255)))
                else:
                    f.write(struct.pack("<IB", start, min(length_hex, 255)))
            for b in backup_blocks:
                bdata = b.get("backup_data") or b""
                f.write(b"\x00")
                f.write(_wvar(len(bdata)))
                f.write(bdata)


def read_piarc_v3(path):
    with open(path, "rb") as f:
        magic = f.read(4)
        if magic != PIAR_MAGIC:
            raise ValueError("bad magic")
        version = struct.unpack("<B", f.read(1))[0]
        flags = struct.unpack("<B", f.read(1))[0]
        (pi_precision,) = struct.unpack("<Q", f.read(8))
        (nf,) = struct.unpack("<I", f.read(4))
        files = []
        for _ in range(nf):
            (name_len,) = struct.unpack("<B", f.read(1))
            name = f.read(name_len).decode("utf-8")
            (orig_size,) = struct.unpack("<Q", f.read(8))
            (xor_key,) = struct.unpack("<B", f.read(1))
            (nb,) = struct.unpack("<I", f.read(4))
            blocks = []
            for _b in range(nb):
                hdr = f.read(1)[0]
                if hdr == 0x80:
                    start, count, step = struct.unpack("<HHB", f.read(5))
                    for k in range(count):
                        pos = start + k * step
                        blocks.append({"start_pos": pos, "end_pos": pos + 4, "length_hex": 4})
                elif hdr == 0x82:
                    start, count, step = struct.unpack("<IHB", f.read(7))
                    for k in range(count):
                        pos = start + k * step
                        blocks.append({"start_pos": pos, "end_pos": pos + 4, "length_hex": 4})
                elif hdr == 0x40:
                    start, length = struct.unpack("<HB", f.read(3))
                    blocks.append({"start_pos": start, "end_pos": start + length, "length_hex": length})
                elif hdr == 0x20:
                    start, length = struct.unpack("<IB", f.read(5))
                    blocks.append({"start_pos": start, "end_pos": start + length, "length_hex": length})
                else:
                    osize = _rvar(f)
                    bdata = f.read(osize)
                    blocks.append({"orig_size": osize, "backup_data": bdata})
            files.append({"name": name, "orig_size": orig_size,
                          "xor_key": xor_key, "blocks": blocks})
    return {"version": version, "flags": flags, "pi_precision": pi_precision, "files": files}
