#!/usr/bin/env python3
"""Честное сравнение: наш π-архив (v6d+LZ) против brotli-11 / zstd-19 / lzma-9 / bz2-9.

Плюс «трудные» случаи: реальный бинарник (кусок ELF) и случайные данные.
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

from utils.piarc_auto import decompress_best  # noqa: E402
from utils.piarc_parallel import compress_best as par_best  # noqa: E402

ZC = zstd.ZstdCompressor(level=19)
CODECS = {
    "zstd-19": lambda d: ZC.compress(d),
    "brotli-11": lambda d: brotli.compress(d, quality=11),
    "lzma-9": lambda d: lzma.compress(d, preset=9),
    "bz2-9": lambda d: bz2.compress(d, 9),
}


def main():
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:500_000]
    cases = {f: (ROOT / "test_compare" / f).read_bytes()
             for f in ("long_repeat.bin", "text_utf8.txt", "text_repeated.txt",
                       "low_entropy.bin", "random.bin")}
    # трудные случаи
    cases["elf_head.bin"] = Path("/usr/bin/python3").read_bytes()[:65536]
    import gzip
    cases["gz_stream.bin"] = gzip.compress(b"x" * 50000)[:4096]

    print(f"{'данные':20s} {'orig':>7s} {'π v6d+LZ':>9s} {'%':>7s} "
          f"{'brotli':>7s} {'zstd':>7s} {'lzma':>7s} {'bz2':>7s} {'кто лучше':>12s}")
    for name, data in cases.items():
        blob, info = par_best(data, pi)
        ok = decompress_best(blob, pi) == data
        sizes = {c: len(fn(data)) for c, fn in CODECS.items()}
        best_c = min(sizes, key=sizes.get)
        w = "мы" if len(blob) < sizes[best_c] else best_c
        print(f"{name:20s} {len(data):7d} {len(blob):9d} "
              f"{100*(len(data)-len(blob))/len(data):+7.2f} "
              f"{sizes['brotli-11']:7d} {sizes['zstd-19']:7d} "
              f"{sizes['lzma-9']:7d} {sizes['bz2-9']:7d} "
              f"{w:>12s}{'' if ok else '  RT-FAIL'}"
              f"  [{info['fmt']} {info['const']} {info.get('tf')}]")


if __name__ == "__main__":
    main()
