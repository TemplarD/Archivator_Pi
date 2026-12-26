#!/usr/bin/env python3
"""Можно ли сжать ещё раз ПОСЛЕ обычного архиватора (π-слой поверх)?

Для каждого тестового файла:
  • baseline: zstd-19, brotli-11, lzma-9 (xz), bz2-9
  • затем π-слой (PIARC v6c auto) на выходе лучшего архиватора
  • и обратный порядок: π-слой → zstd
Плюс отдельно: чем вообще жмутся наши .bin-файлы.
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
from utils.piarc_auto import compress_best, decompress_best  # noqa: E402

FILES = ["text_utf8.txt", "text_repeated.txt", "long_repeat.bin",
         "low_entropy.bin", "random.bin"]
ZC = zstd.ZstdCompressor(level=19)

CODECS = {
    "zstd-19": lambda d: ZC.compress(d),
    "brotli-11": lambda d: brotli.compress(d, quality=11),
    "lzma-9": lambda d: lzma.compress(d, preset=9),
    "bz2-9": lambda d: bz2.compress(d, 9),
}


def main():
    pi_hex = (ROOT / "data" / "pi_storage" / "pi_hex_100000000.txt").read_text().strip()
    pi_bytes = bytes.fromhex(pi_hex[:1_000_000])

    print("=== 1. Чем жмутся тестовые файлы (размер после кодека, orig = 100 %) ===")
    print(f"{'файл':20s} {'orig':>7s} " + " ".join(f"{c:>10s}" for c in CODECS))
    best_codec = {}
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        row = []
        sizes = {}
        for cname, fn in CODECS.items():
            out = fn(data)
            sizes[cname] = len(out)
            row.append(f"{len(out):10d}")
        best_codec[f] = min(sizes, key=sizes.get)
        print(f"{f:20s} {len(data):7d} " + " ".join(row)
              + f"   лучший: {best_codec[f]}")

    print("\n=== 2. π-слой ПОВЕРХ лучшего архиватора ===")
    print(f"{'файл':20s} {'кодек':>10s} {'кодек':>7s} {'+π-слой':>8s} {'Δ':>6s} "
          f"{'итог vs orig':>13s} {'roundtrip':>9s}")
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        cname = best_codec[f]
        packed = CODECS[cname](data)
        t0 = time.time()
        blob, info = compress_best(packed, pi_bytes, fast=True)
        ok = decompress_best(blob, pi_bytes) == packed
        delta = len(blob) - len(packed)
        print(f"{f:20s} {cname:>10s} {len(packed):7d} {len(blob):8d} {delta:+6d} "
              f"{100*(len(data)-len(blob))/len(data):+12.2f}% {str(ok):>9s} "
              f"({time.time()-t0:.0f} с) {info['fmt']} {info.get('const')} "
              f"{info.get('tf', info.get('xor_keys'))}")

    print("\n=== 3. Обратный порядок: π-слой → zstd-19 ===")
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        blob, info = compress_best(data, pi_bytes, fast=True)
        after = ZC.compress(blob)
        print(f"{f:20s} π={len(blob):7d} → zstd={len(after):7d} "
              f"(итог {100*(len(data)-len(after))/len(data):+.2f} % от orig)")


if __name__ == "__main__":
    main()
