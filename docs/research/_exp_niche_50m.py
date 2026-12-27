#!/usr/bin/env python3
"""Глубокий словарь D = 50 МБ (все 100M hex-цифр π) на «удобных для π» данных.

Сравнение с brotli/zstd/lzma/bz2 на данных, где π-словарь — это именно то, что нужно:
срезы π с дальних позиций (за пределами 4 МБ), их xor-«шифры», мозаика кусков π.
"""
import bz2
import lzma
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
D = 50_000_000


def main():
    t0 = time.time()
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:D]
    buf = pi[:D]
    idx = F.build_index(buf, 3)
    print(f"словарь D={len(buf):,} байт, индекс {time.time()-t0:.1f} с\n")
    import random
    rnd = random.Random(7)
    cases = {
        "slice@30MB": buf[30_000_000:30_000_000 + 4096],
        "slice@30MB_xor90": bytes(b ^ 90 for b in buf[30_000_000:30_000_000 + 4096]),
        "mosaic_24x512": b"".join(
            buf[rnd.randrange(0, D - 512):][:512] for _ in range(24)),
    }
    print(f"{'данные':18s} {'orig':>6s} {'π-архив':>8s} {'%':>7s} {'brotli':>7s} "
          f"{'zstd':>7s} {'lzma':>7s} {'bz2':>6s} {'выигрыш':>9s}")
    for name, data in cases.items():
        best = None
        for prm in ((0, 90) if "xor" in name else (0,)):
            d = v6c.transform(data, v6c.TF_KINDS["xor"], prm)
            refs = F.find_refs_np(d, buf, idx, D, k=3)
            blob = v6d.encode_refs(d, [buf], refs, near=D, tf_kind=1, tf_param=prm,
                                   const_id=NAMES.index("pi"))
            if v6d.decode(blob, [buf]) != data:
                continue
            if best is None or len(blob) < len(best[0]):
                best = (blob, prm)
        b = len(best[0])
        br = len(brotli.compress(data, quality=11))
        print(f"{name:18s} {len(data):6d} {b:8d} {100*(len(data)-b)/len(data):+7.2f} "
              f"{br:7d} {len(ZC.compress(data)):7d} "
              f"{len(lzma.compress(data, preset=9)):7d} {len(bz2.compress(data, 9)):6d} "
              f"{br/b:8.1f}x  [rt OK, tf=xor={best[1]}]")


if __name__ == "__main__":
    main()
