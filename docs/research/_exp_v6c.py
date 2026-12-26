#!/usr/bin/env python3
"""v6c: границы длин, семейство преобразований, словари-константы, ступенчатые позиции."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import gmpy2  # noqa: E402
from gmpy2 import mpfr, mpz, floor, const_pi, get_context  # noqa: E402

from utils.piarc_v6c import encode as enc_c, decode as dec_c  # noqa: E402

D_BYTES = 131_072          # 2^17 байт на словарь
HEX_LEN = 2 * D_BYTES


def hexdigits(val, n_hex: int) -> str:
    """val (mpfr) → n_hex hex-цифр дробной части."""
    get_context().precision = int(4 * n_hex * 1.1) + 256
    v = floor(val * mpz(16) ** n_hex)
    return mpz(v).digits(16).rjust(n_hex, "0")[:n_hex]


def make_constants(n_hex: int):
    get_context().precision = int(4 * n_hex * 1.2) + 512
    pi = const_pi()
    consts = {
        "pi": pi,
        "2pi": pi * 2,
        "pi/2": pi / 2,
        "pi^2": pi * pi,
        "sqrt2": gmpy2.sqrt(2),
        "e": gmpy2.exp(1),
        "phi": (1 + gmpy2.sqrt(5)) / 2,
        "ln2": gmpy2.log(2),
    }
    out = {}
    for name, v in consts.items():
        frac = v - floor(v)
        out[name] = bytes.fromhex(hexdigits(frac, n_hex)[:2 * (n_hex // 2)])
    return out


def main():
    files = ["text_utf8.txt", "long_repeat.bin", "text_repeated.txt"]
    data = {f: (ROOT / "test_compare" / f).read_bytes() for f in files}

    t0 = time.time()
    consts = make_constants(HEX_LEN)
    print(f"константы: {list(consts)} по {len(consts['pi']):,} байт ({time.time()-t0:.1f} с)")
    pi_dict = consts["pi"]

    # --- 1. ступенчатые позиции: near = D/8 vs near = D
    print("\n=== 1. Ступенчатые позиции (π, без трансформации) ===")
    for f in files:
        d = data[f]
        a = enc_c(d, [pi_dict], near=len(pi_dict))                # один тир
        b = enc_c(d, [pi_dict], near=len(pi_dict) // 8)           # near/far
        assert dec_c(a, [pi_dict]) == d and dec_c(b, [pi_dict]) == d
        print(f"{f:20s} один тир: {len(a):6d}   near/far: {len(b):6d}  "
              f"Δ={len(b)-len(a):+d}")

    # --- 2. словари-константы (K=1, 2, 4, 8)
    print("\n=== 2. Словари-константы (K шт., near=D/8) ===")
    names = ["pi", "2pi", "pi/2", "pi^2", "sqrt2", "e", "phi", "ln2"]
    for f in files:
        d = data[f]
        row = []
        for K in (1, 2, 4, 8):
            dicts = [consts[n] for n in names[:K]]
            blob = enc_c(d, dicts, near=len(pi_dict) // 8)
            assert dec_c(blob, dicts) == d
            row.append(f"K={K}:{len(blob)}")
        print(f"{f:20s} " + "  ".join(row))

    # --- 3. семейство преобразований
    print("\n=== 3. Преобразования (K=1 π, near=D/8) ===")
    for f in files:
        d = data[f]
        sizes = {}
        from utils.piarc_v6c import TF_KINDS
        for kind, params in (("none", [0]), ("xor", range(64)),
                             ("add", range(64)), ("rot", range(1, 8))):
            best = None
            for prm in params:
                blob = enc_c(d, [pi_dict], near=len(pi_dict) // 8,
                             tf_kind=TF_KINDS[kind], tf_param=prm)
                if best is None or len(blob) < best[0]:
                    best = (len(blob), prm)
            assert dec_c(enc_c(d, [pi_dict], near=len(pi_dict) // 8,
                               tf_kind=TF_KINDS[kind], tf_param=best[1]),
                         [pi_dict]) == d
            sizes[kind] = best
        print(f"{f:20s} " + "  ".join(f"{k}:{v[0]}(p={v[1]})" for k, v in sizes.items()))

    # --- 4. границы длин матчей
    print("\n=== 4. Границы длин: max_match (min задаётся ценой) ===")
    for f in files[:1]:
        d = data[f]
        for mm in (16, 32, 64, 256, 1024):
            blob = enc_c(d, [pi_dict], near=len(pi_dict) // 8, max_match=mm)
            assert dec_c(blob, [pi_dict]) == d
            print(f"{f:20s} max_match={mm:5d} → {len(blob)}")


if __name__ == "__main__":
    main()
