#!/usr/bin/env python3
"""Адаптивность по чанкам: у каждого чанка свои константа/трансформация/тиры.

Меряем сумму размеров чанков (с их заголовками) против одного конфига на файл.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_v6c import (TF_KINDS, index3, find_refs, transform,  # noqa: E402
                             encode_refs, decode as dec_c)
from utils.piarc_consts import NAMES, available, get_constant  # noqa: E402

D = 125_000
SINGLE = {"text_utf8.txt": 10815, "text_repeated.txt": 8241,
          "long_repeat.bin": 12024, "low_entropy.bin": 102037}


def main():
    pi_hex = (ROOT / "data/pi_storage/pi_hex_100000000.txt").read_text().strip()
    pi_bytes = bytes.fromhex(pi_hex[:2 * D])[:D]
    names = available()

    bufs = {}
    for n in names:
        buf = pi_bytes if n == "pi" else get_constant(n, D)
        bufs[n] = (buf[:D], index3(buf[:D]))

    print("=== по-чанковая адаптация (chunk=4096) ===")
    print(f"{'файл':18s} {'один конфиг':>11s} {'чанки':>8s} {'Δ':>7s}  конфиги чанков")
    for f, single in SINGLE.items():
        data = (ROOT / "test_compare" / f).read_bytes()
        if len(data) > 25_000:
            continue
        chunks = [data[i:i + 4096] for i in range(0, len(data), 4096)]
        total = 0
        cfgs = []
        for ch in chunks:
            best = None
            for n in names:
                buf, idx = bufs[n]
                for near in (D, D // 8):
                    for kind in ("xor", "add"):
                        for prm in range(0, 64, 4):
                            d = transform(ch, TF_KINDS[kind], prm)
                            refs = find_refs(d, [buf], [idx], near=near)
                            blob = encode_refs(d, [buf], refs, near=near,
                                               tf_kind=TF_KINDS[kind], tf_param=prm)
                            if best is None or len(blob) < best[0]:
                                best = (len(blob), n, kind, prm, near, blob, buf)
            assert dec_c(best[5], [best[6]]) == ch
            total += best[0]
            cfgs.append(f"{best[1]}/{best[2]}{best[3]}")
        print(f"{f:18s} {single:11d} {total:8d} {total-single:+7d}  "
              + " ".join(cfgs[:4]))


if __name__ == "__main__":
    t0 = time.time()
    main()
    print(f"\nвсего {time.time()-t0:.0f} с")
