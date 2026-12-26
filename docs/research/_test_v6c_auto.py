#!/usr/bin/env python3
"""v6c auto: перебор D × преобразований (xor/add/rot) + гистограмма длин матчей.

Индекс 3-граммов π строится ОДИН раз на D (иначе перебор 400+ вариантов
слишком медленный).
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_v6c import (encode_refs, decode as dec_c, TF_KINDS,  # noqa: E402
                             index3, find_refs, transform)

FILES = ["text_utf8.txt", "text_repeated.txt", "long_repeat.bin",
         "random.bin", "low_entropy.bin"]
V6B = {"text_utf8.txt": 11038, "text_repeated.txt": 8371,
       "long_repeat.bin": 15749, "random.bin": 8056, "low_entropy.bin": 102011}


def main():
    pi_hex = (ROOT / "data" / "pi_storage" / "pi_hex_100000000.txt").read_text().strip()
    pi_all = bytes.fromhex(pi_hex[:1_000_000])       # 500k байт максимум

    print(f"{'файл':20s} {'v6b auto':>9s} {'v6c best':>9s} {'Δ':>6s} {'D':>8s} "
          f"{'tf':>10s} {'MATCH':>6s}")
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        big = len(data) > 50_000
        best = None
        for D in (125_000, 250_000, 500_000):
            pi = pi_all[:D]
            idx = index3(pi)
            variants = [("none", 0)]
            step = 4 if big else 1
            variants += [("xor", p) for p in range(0, 64, step)]
            variants += [("add", p) for p in range(0, 64, step)]
            variants += [("rot", p) for p in range(1, 8)]
            for kind, prm in variants:
                d = transform(data, TF_KINDS[kind], prm)
                refs = find_refs(d, [pi], [idx], near=len(pi))
                blob = encode_refs(d, [pi], refs, near=len(pi),
                                   tf_kind=TF_KINDS[kind], tf_param=prm)
                if best is None or len(blob) < best[0]:
                    best = (len(blob), D, kind, prm, blob, pi)
        size, D, kind, prm, blob, pi = best
        assert dec_c(blob, [pi]) == data
        print(f"{f:20s} {V6B[f]:9d} {size:9d} {size-V6B[f]:+6d} {D:8,d} "
              f"{kind}={prm:<6d} {'OK':>6s}")

    print("\n=== гистограмма длин матчей (text_utf8, D=125k байт) ===")
    data = (ROOT / "test_compare" / "text_utf8.txt").read_bytes()
    pi = pi_all[:125_000]
    idx = index3(pi)
    for kind, prm in (("none", 0), ("xor", 54)):
        d = transform(data, TF_KINDS[kind], prm)
        refs = find_refs(d, [pi], [idx], near=len(pi))
        hist = {}
        for _off, ln, _did, _p in refs:
            hist[ln] = hist.get(ln, 0) + 1
        print(f"  {kind}={prm}: ссылок {sum(hist.values())}, длины "
              + ", ".join(f"{k}Б:{v}" for k, v in sorted(hist.items())))


if __name__ == "__main__":
    t0 = time.time()
    main()
    print(f"\nвсего {time.time()-t0:.0f} с")
