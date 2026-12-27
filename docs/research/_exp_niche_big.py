#!/usr/bin/env python3
"""Ниша π: большие словари (D = 4M / 20M байт из 100M hex-цифр) на данных «из π».

Если файл — фрагменты π (в т.ч. xor/сдвиг), ссылка стоит O(1), а brotli/zstd такие
данные не жмут вообще. Это и есть собственное преимущество π-архиватора.
"""
import sys
import time
from pathlib import Path

import brotli
import zstandard as zstd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d, v6c_fast as F  # noqa: E402
from utils.piarc_consts import NAMES  # noqa: E402

ZC = zstd.ZstdCompressor(level=19)


def run_case(name, data, pi, D, kinds=("xor", "add"), prms=(0,)):
    buf = pi[:D]
    idx = F.build_index(buf, 3)
    best = None
    for kind in kinds:
        for prm in prms:
            d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
            refs = F.find_refs_np(d, buf, idx, D, k=3)
            blob = v6d.encode_refs(d, [buf], refs, near=D,
                                   tf_kind=v6c.TF_KINDS[kind], tf_param=prm,
                                   const_id=NAMES.index("pi"))
            if v6d.decode(blob, [buf]) != data:
                continue
            if best is None or len(blob) < len(best[0]):
                best = (blob, kind, prm, len(refs))
    b = len(best[0])
    print(f"{name:18s} orig={len(data):6d} D={D:>9,} → π-архив={b:6d} "
          f"({100*(len(data)-b)/len(data):+7.2f} %)  ссылок={best[3]:5d} "
          f"tf={best[1]}={best[2]}  brotli={len(brotli.compress(data, quality=11)):6d} "
          f"zstd={len(ZC.compress(data)):6d}  [rt OK]")
    return b


def main():
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())
    import random
    rnd = random.Random(42)
    cases = {
        "pi_slice_4k": pi[1000:1000 + 4096],
        "pi_slice_4k_xor90": bytes(b ^ 90 for b in pi[1_000_000:1_000_000 + 4096]),
        "pi_mosaic_12k": b"".join(
            pi[rnd.randrange(0, 4_000_000):][:512] for _ in range(24)),
    }
    for D in (250_000, 4_000_000):
        t0 = time.time()
        for name, data in cases.items():
            run_case(name, data, pi, D, prms=(0, 90) if "xor90" in name else (0,))
        print(f"  (D={D:,} — {time.time()-t0:.1f} с)\n")


if __name__ == "__main__":
    main()
