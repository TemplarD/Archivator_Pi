#!/usr/bin/env python3
"""Roundtrip тест PIARC v4 (π-only, без предсжатия) + честный замер.

Для каждого тестового файла:
  encode_pi_file → write_piarc_v4 → decode_piarc_v4 → сверка с оригиналом.
Печатает размер архива, π-gain и MATCH.
"""
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from compression.pi_cpp_accelerator import CPPAccelerator
from utils.piarc_v4 import (build_index, encode_pi_file, ops_size,
                            write_piarc_v4, decode_piarc_v4)

FILES = ["text_repeated.txt", "low_entropy.bin", "random.bin",
         "long_repeat.bin", "text_utf8.txt"]


def main():
    acc = CPPAccelerator(use_cpp=True)
    pi = acc.generate_pi(1_000_000, num_workers=39)
    print(f"π: {len(pi)} digits")
    idx = build_index(pi, 4)

    print(f"{'file':20s} {'orig':>8s} {'archive':>8s} {'π-gain':>8s} "
          f"{'ratio':>7s} {'ops':>6s} MATCH")
    for name in FILES:
        data = (ROOT / "test_compare" / name).read_bytes()
        t0 = time.time()
        ops = encode_pi_file(data, pi, idx=idx, min_match_hex=4)
        out = ROOT / "_v4_tmp.piarc"
        write_piarc_v4(str(out), [{"name": name, "orig_size": len(data),
                                   "ops": ops}], pi_precision=1_000_000)
        size = os.path.getsize(out)
        rec, _ = decode_piarc_v4(str(out), pi)
        ok = rec[0]["data"] == data
        print(f"{name:20s} {len(data):8d} {size:8d} {size-len(data):+8d} "
              f"{len(data)/size:6.2f}x {len(ops):6d} {ok}")
        out.unlink()


if __name__ == "__main__":
    main()
