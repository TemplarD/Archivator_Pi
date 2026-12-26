#!/usr/bin/env python3
"""Два эксперимента:
  A) несколько констант ОДНОВРЕМЕННО в одном архиве (K=2,3,8) — цена индекса log2 K бит;
  B) скан D вверх (125k…2M байт) под лучшей константой и трансформацией файла.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_v6c import (TF_KINDS, index3, find_refs, transform,  # noqa: E402
                             encode_refs, decode as dec_c)
from utils.piarc_consts import NAMES, get_constant  # noqa: E402

# лучшие конфиги из предыдущего замера: файл -> (const, D, near_frac, kind, prm)
BEST = {
    "long_repeat.bin": ("2pi", 250_000, 1, "add", 45),
    "text_utf8.txt": ("ln2", 250_000, 8, "xor", 60),
    "text_repeated.txt": ("pi", 125_000, 8, "add", 3),
    "low_entropy.bin": ("sqrt2", 250_000, 8, "add", 8),
}
SECOND = {"long_repeat.bin": "pi", "text_utf8.txt": "pi",
          "text_repeated.txt": "e", "low_entropy.bin": "pi"}
THIRD = {"long_repeat.bin": "e", "text_utf8.txt": "sqrt2",
         "text_repeated.txt": "phi", "low_entropy.bin": "ln2"}


def pi_or_const(name, D, pi_hex):
    if name == "pi":
        return bytes.fromhex(pi_hex[:2 * D])[:D]
    return get_constant(name, D)[:D]


def main():
    pi_hex = (ROOT / "data/pi_storage/pi_hex_100000000.txt").read_text().strip()

    print("=== A. Несколько констант одновременно (K=1,2,3) ===")
    print(f"{'файл':18s} {'K=1':>7s} {'K=2':>7s} {'K=3':>7s}  константы")
    cache = {}
    for f, (cname, D, nearf, kind, prm) in BEST.items():
        data = (ROOT / "test_compare" / f).read_bytes()
        names = [cname, SECOND[f], THIRD[f]]
        dicts, idxs = [], []
        for n in names:
            key = (n, D)
            if key not in cache:
                buf = pi_or_const(n, D, pi_hex)
                cache[key] = (buf, index3(buf))
            dicts.append(cache[key][0])
            idxs.append(cache[key][1])
        sizes = []
        for K in (1, 2, 3):
            d = transform(data, TF_KINDS[kind], prm)
            refs = find_refs(d, dicts[:K], idxs[:K], near=D // nearf)
            blob = encode_refs(d, dicts[:K], refs, near=D // nearf,
                               tf_kind=TF_KINDS[kind], tf_param=prm)
            assert dec_c(blob, dicts[:K]) == data
            sizes.append(len(blob))
        print(f"{f:18s} {sizes[0]:7d} {sizes[1]:7d} {sizes[2]:7d}  "
              f"{names[0]},{names[1]},{names[2]}")

    print("\n=== B. Скан D вверх (та же константа+трансформация) ===")
    print(f"{'файл':18s} " + " ".join(f"{D//1000:>7d}k" for D in
                                       (125_000, 250_000, 500_000, 1_000_000, 2_000_000)))
    for f, (cname, D0, nearf, kind, prm) in BEST.items():
        data = (ROOT / "test_compare" / f).read_bytes()
        row = []
        for D in (125_000, 250_000, 500_000, 1_000_000, 2_000_000):
            buf = pi_or_const(cname, D, pi_hex)
            idx = index3(buf)
            d = transform(data, TF_KINDS[kind], prm)
            refs = find_refs(d, [buf], [idx], near=D // nearf)
            blob = encode_refs(d, [buf], refs, near=D // nearf,
                               tf_kind=TF_KINDS[kind], tf_param=prm)
            assert dec_c(blob, [buf]) == data
            row.append(f"{len(blob):8d}")
        print(f"{f:18s} " + " ".join(row))


if __name__ == "__main__":
    t0 = time.time()
    main()
    print(f"\nвсего {time.time()-t0:.0f} с")
