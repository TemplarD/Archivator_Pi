#!/usr/bin/env python3
"""Итоговый авто-поиск: v6b (байты, xor) vs v6c (трансформации + тиры near/far)."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_v6c import (encode_refs, decode as dec_c, TF_KINDS,  # noqa: E402
                             index3, find_refs, transform)
from utils.piarc_v6b import encode as enc_b, decode as dec_b  # noqa: E402

FILES = ["text_utf8.txt", "text_repeated.txt", "long_repeat.bin",
         "random.bin", "low_entropy.bin"]


def main():
    pi_hex = (ROOT / "data" / "pi_storage" / "pi_hex_100000000.txt").read_text().strip()
    pi_all = bytes.fromhex(pi_hex[:1_000_000])

    print(f"{'файл':18s} {'orig':>7s} {'v6b':>7s} {'v6c':>7s} {'лучший':>7s} "
          f"{'%':>7s} {'конфиг':>26s} {'MATCH':>6s}")
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        big = len(data) > 50_000
        # v6b (без трансформации: xor уже внутри v6b)
        b_best = None
        for D in (125_000, 250_000, 500_000):
            bl = enc_b(data, pi_all[:D], xor_keys=16 if big else 64)
            if b_best is None or len(bl) < b_best[0]:
                b_best = (len(bl), D)

        # v6c: трансформации + near/far
        c_best = None
        step = 4 if big else 1
        for D in (125_000, 250_000):
            pi = pi_all[:D]
            idx = index3(pi)
            for near in (D, D // 8):
                for kind in ("xor", "add"):
                    for prm in range(0, 64, step):
                        d = transform(data, TF_KINDS[kind], prm)
                        refs = find_refs(d, [pi], [idx], near=near)
                        blob = encode_refs(d, [pi], refs, near=near,
                                           tf_kind=TF_KINDS[kind], tf_param=prm)
                        if c_best is None or len(blob) < c_best[0]:
                            c_best = (len(blob), D, near, kind, prm, blob, pi)

        size_c, D_c, near_c, kind_c, prm_c, blob_c, pi_c = c_best
        assert dec_c(blob_c, [pi_c]) == data
        best = min(b_best[0], size_c)
        cfg = (f"v6c D={D_c//1000}k near={'D' if near_c == D_c else 'D/8'} "
               f"{kind_c}={prm_c}")
        print(f"{f:18s} {len(data):7d} {b_best[0]:7d} {size_c:7d} {best:7d} "
              f"{100*(len(data)-best)/len(data):+7.2f} {cfg:>26s} {'OK':>6s}")


if __name__ == "__main__":
    t0 = time.time()
    main()
    print(f"\nвсего {time.time()-t0:.0f} с")
