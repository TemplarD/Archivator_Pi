#!/usr/bin/env python3
"""Константы как ещё один рычаг: перебор (константа × трансформация) и
склеенный словарь из всех констант.

Два режима:
  A) одна константа на архив (в заголовке 1 байт id) — бесплатно по битам,
     но даёт K× больше вариантов поиска;
  B) K констант одновременно (индекс словаря log2 K бит на ссылку) и
     склеенный словарь (π||2π||π/2||…) как один большой словарь.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import gmpy2  # noqa: E402
from gmpy2 import mpfr, mpz, floor, const_pi, get_context  # noqa: E402

from utils.piarc_v6c import (encode_refs, decode as dec_c, TF_KINDS,  # noqa: E402
                             index3, find_refs, transform)

D_BYTES = 131_072
HEX_LEN = 2 * D_BYTES
FILES = ["text_utf8.txt", "text_repeated.txt", "long_repeat.bin", "random.bin"]


def hexdigits(val, n_hex: int) -> str:
    get_context().precision = int(4 * n_hex * 1.1) + 256
    v = floor(val * mpz(16) ** n_hex)
    return mpz(v).digits(16).rjust(n_hex, "0")[:n_hex]


def make_constants(n_hex: int):
    get_context().precision = int(4 * n_hex * 1.2) + 512
    pi = const_pi()
    consts = {
        "pi": pi, "2pi": pi * 2, "pi/2": pi / 2, "pi^2": pi * pi,
        "sqrt2": gmpy2.sqrt(2), "e": gmpy2.exp(1),
        "phi": (1 + gmpy2.sqrt(5)) / 2, "ln2": gmpy2.log(2),
    }
    out = {}
    for name, v in vals(consts):
        out[name] = bytes.fromhex(hexdigits(v - floor(v), n_hex)[:2 * (n_hex // 2)])
    return out


def vals(d):
    return list(d.items())


def best_for(data, pi, idx, n_hex=None, kinds=("xor",), params=range(64)):
    best = None
    for kind in kinds:
        for prm in params:
            d = transform(data, TF_KINDS[kind], prm)
            refs = find_refs(d, [pi], [idx], near=len(pi))
            blob = encode_refs(d, [pi], refs, near=len(pi),
                               tf_kind=TF_KINDS[kind], tf_param=prm)
            if best is None or len(blob) < best[0]:
                best = (len(blob), kind, prm, blob)
    return best


def main():
    t0 = time.time()
    consts = make_constants(HEX_LEN)
    print(f"константы готовы за {time.time()-t0:.1f} с: " + ", ".join(consts))

    idxs = {name: index3(buf) for name, buf in consts.items()}
    print(f"индексы 3-граммов: {time.time()-t0:.1f} с\n")

    print("=== A. Одна константа на архив (перебор constant × xor-ключ) ===")
    best_overall = {}
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        rows = []
        for name, buf in consts.items():
            size, kind, prm, blob = best_for(data, buf, idxs[name])
            rows.append((size, name, prm))
        rows.sort()
        best_overall[f] = rows[0]
        top = "  ".join(f"{n}:{s}(k={p})" for s, n, p in rows[:4])
        print(f"{f:18s} лучший={rows[0][1]}:{rows[0][0]}   {top}")

    print("\n=== B. Склеенный словарь из всех констант (8×131072 = 1M байт) ===")
    names = list(consts)
    cat = b"".join(consts[n] for n in names)
    idx_cat = index3(cat)
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        size, kind, prm, blob = best_for(data, cat, idx_cat)
        print(f"{f:18s} cat-словарь: {size} (xor={prm})  "
              f"vs одна π: {best_overall[f][0]} ({best_overall[f][1]})")


if __name__ == "__main__":
    main()
