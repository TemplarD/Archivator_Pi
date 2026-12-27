#!/usr/bin/env python3
"""2-байтные трансформации (период 2): xor/add с ключом (k0, k1), чередующимся по байтам.

Проверяем, выигрывают ли они у 1-байтных (текущий лучший: text_utf8 233 Б,
text_repeated 219 Б, long_repeat 130 Б).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d, v6c_fast as F  # noqa: E402
from utils.piarc_consts import get_constant, NAMES  # noqa: E402

CASES = {
    "text_utf8.txt": ("2pi", 125_000, 233),
    "text_repeated.txt": ("pi", 250_000, 219),
    "long_repeat.bin": ("2pi", 250_000, 130),
}


def tf2(data: bytes, kind: str, k0: int, k1: int) -> bytes:
    out = bytearray(len(data))
    for i, b in enumerate(data):
        k = k0 if (i & 1) == 0 else k1
        out[i] = (b ^ k) if kind == "xor" else ((b + k) & 0xFF)
    return bytes(out)


def enc(data, buf, idx, kind, k0, k1, near):
    d = tf2(data, kind, k0, k1)
    refs = F.find_refs_np(d, buf, idx, near, k=3)
    return len(v6d.encode_refs(d, [buf], refs, near=near, tf_kind=1, tf_param=k0,
                               const_id=0)), refs


def main():
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:500_000]
    print(f"{'файл':20s} {'1-байтный':>10s} {'2-байтный':>10s} {'Δ':>7s} {'ключ':>12s}")
    for f, (cname, D, best1) in CASES.items():
        data = (ROOT / "test_compare" / f).read_bytes()
        buf = pi[:D] if cname == "pi" else get_constant(cname, D)[:D]
        idx = F.build_index(buf, 3)
        best = None
        for kind in ("xor", "add"):
            for k0 in range(0, 256, 16):
                for k1 in range(0, 256, 16):
                    for near in (D, D // 8):
                        sz, _ = enc(data, buf, idx, kind, k0, k1, near)
                        if best is None or sz < best[0]:
                            best = (sz, kind, k0, k1, near)
        print(f"{f:20s} {best1:10d} {best[0]:10d} {best[0]-best1:+7d} "
              f"{best[1]}({best[2]},{best[3]}) n={best[4]}")


if __name__ == "__main__":
    main()
