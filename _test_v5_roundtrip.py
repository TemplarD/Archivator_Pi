#!/usr/bin/env python3
"""v5: roundtrip + реальный размер архива на decimal-π и hex-π словарях."""
import os
import sys
import math
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from compression.pi_cpp_accelerator import CPPAccelerator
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
    for i, (ppos, b) in enumerate(refs):
        g = gaps[i]
        if g:
            out += data[pos:pos + g]
            pos += g
        pos += b
    tail = gaps[-1]
    if tail:
        out += data[pos:pos + tail]
    return bytes(out)


def run(label, pi):
    D = len(pi)
    C = math.log2(D) / 8
    idx = build_index(pi)
    print(f"\n=== {label}: D={D}, C={C:.2f} B")
    print(f"{'file':20s} {'orig':>7s} {'refs':>6s} {'raw':>7s} {'archive':>8s} "
          f"{'π-gain':>8s} {'ratio':>6s} MATCH")
    for name in FILES:
        data = (ROOT / "test_compare" / name).read_bytes()
        refs, gaps, tail = find_refs(data, pi, idx, C)
        raw = build_raw_blob(data, refs, gaps)
        fo = {"name": name, "orig_size": len(data), "refs": refs, "gaps": gaps,
              "tail_gap": tail, "raw_blob": raw}
        out = "_v5_tmp.piarc"
        write_v5(out, [fo], pi_precision=D)
        size = os.path.getsize(out)
        dec, _ = decode_v5(out, pi)
        ok = dec[0]["data"] == data
        print(f"{name:20s} {len(data):7d} {len(refs):6d} {len(raw):7d} {size:8d} "
              f"{size-len(data):+8d} {len(data)/size:5.2f}x {ok}")
        os.unlink(out)


if __name__ == "__main__":
    acc = CPPAccelerator(use_cpp=True)
    run("decimal-π 1M", acc.generate_pi(1_000_000, num_workers=39)[:1_000_000])
    run("hex-π 1M", pi_hex(1_000_000))
