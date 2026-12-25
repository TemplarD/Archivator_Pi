#!/usr/bin/env python3
"""Скан D для v5: где π-ссылки реально начинают окупаться (архив < исходника)."""
import os
import sys
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_v5 import build_index, find_refs, write_v5, decode_v5

FILES = ["text_repeated.txt", "low_entropy.bin", "random.bin",
         "long_repeat.bin", "text_utf8.txt"]


def pi_hex(n):
    import gmpy2
    from gmpy2 import const_pi, floor, mpz
    gmpy2.get_context().precision = 4 * n + 128
    return mpz(floor((const_pi() - 3) * mpz(16) ** n)).digits(16).rjust(n, '0')


def build_raw_blob(data, refs, gaps):
    out = bytearray()
    pos = 0
    for i in range(len(refs)):
        g = gaps[i]
        if g:
            out += data[pos:pos + g]; pos += g
        pos += refs[i][1]
    if gaps[-1]:
        out += data[pos:pos + gaps[-1]]
    return bytes(out)


def run(D, pi):
    C = math.log2(D) / 8
    idx = build_index(pi)
    print(f"\n=== hex-π D={D:,}  C={C:.2f} B")
    print(f"{'file':20s} {'orig':>7s} {'refs':>6s} {'raw':>7s} {'archive':>8s} "
          f"{'π-gain':>8s} MATCH")
    for name in FILES:
        data = (ROOT / "test_compare" / name).read_bytes()
        refs, gaps, tail = find_refs(data, pi, idx, C)
        raw = build_raw_blob(data, refs, gaps)
        fo = {"name": name, "orig_size": len(data), "refs": refs, "gaps": gaps,
              "tail_gap": tail, "raw_blob": raw}
        write_v5("_v5s_tmp.piarc", [fo], pi_precision=D)
        size = os.path.getsize("_v5s_tmp.piarc")
        dec, _ = decode_v5("_v5s_tmp.piarc", pi)
        print(f"{name:20s} {len(data):7d} {len(refs):6d} {len(raw):7d} "
              f"{size:8d} {size-len(data):+8d} {dec[0]['data']==data}")
    os.unlink("_v5s_tmp.piarc")


if __name__ == "__main__":
    for D in (2_000_000,):
        run(D, pi_hex(D))
