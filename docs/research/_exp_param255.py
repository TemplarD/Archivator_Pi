#!/usr/bin/env python3
"""Расширенный скан параметра трансформации: 0..255 (а не 0..63)."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_v6c import (TF_KINDS, index3, find_refs, transform,  # noqa: E402
                             encode_refs, decode as dec_c)
from utils.piarc_consts import get_constant  # noqa: E402

BEST = {
    "long_repeat.bin": ("2pi", 250_000, 1, "add", 45, 12024),
    "text_utf8.txt": ("ln2", 250_000, 8, "xor", 60, 10815),
    "text_repeated.txt": ("pi", 125_000, 8, "add", 3, 8241),
}


def main():
    pi_hex = (ROOT / "data/pi_storage/pi_hex_100000000.txt").read_text().strip()
    print(f"{'файл':18s} {'было':>7s} {'стало':>7s} {'Δ':>6s}  конфиг")
    for f, (cname, D, nearf, kind0, prm0, prev) in BEST.items():
        data = (ROOT / "test_compare" / f).read_bytes()
        buf = bytes.fromhex(pi_hex[:2 * D])[:D] if cname == "pi" \
            else get_constant(cname, D)[:D]
        idx = index3(buf)
        best = None
        for kind in ("xor", "add"):
            for prm in range(0, 256):
                d = transform(data, TF_KINDS[kind], prm)
                refs = find_refs(d, [buf], [idx], near=D // nearf)
                blob = encode_refs(d, [buf], refs, near=D // nearf,
                                   tf_kind=TF_KINDS[kind], tf_param=prm)
                if best is None or len(blob) < best[0]:
                    best = (len(blob), kind, prm, blob)
        assert dec_c(best[3], [buf]) == data
        print(f"{f:18s} {prev:7d} {best[0]:7d} {best[0]-prev:+6d}  "
              f"{cname} {best[1]}={best[2]}")


if __name__ == "__main__":
    t0 = time.time()
    main()
    print(f"\nвсего {time.time()-t0:.0f} с")
