#!/usr/bin/env python3
"""Сравнение предсжимателей на тестовых файлах."""
import lzma, zlib, bz2, os, sys
from pathlib import Path

files = {
    "text_repeated.txt", "low_entropy.bin", "random.bin",
    "long_repeat.bin", "text_utf8.txt"
}

try:
    import brotli
    HAS_BROTLI = True
except ImportError:
    HAS_BROTLI = False

try:
    import zstandard as zstd
    HAS_ZSTD = True
except ImportError:
    HAS_ZSTD = False

print(f"{'file':<22} {'orig':>8} {'lzma':>8} {'brotli':>8} {'zstd':>8} {'bzip2':>8} {'gzip':>8} {'zlib':>8}")
for fn in sorted(files):
    data = open(f"test_compare/{fn}", "rb").read()
    lzma_s = len(lzma.compress(data, preset=9))
    bz = len(bz2.compress(data))
    g = len(zlib.compress(data, 9))
    br = "n/a"
    zs = "n/a"
    if HAS_BROTLI:
        br = len(brotli.compress(data, quality=11))
    if HAS_ZSTD:
        zs = len(zstd.ZstdCompressor(level=22).compress(data))
    best = min(lzma_s, int(br) if br != "n/a" else 999999,
               int(zs) if zs != "n/a" else 999999, bz, g, int(g))
    print(f"{fn:<22} {len(data):>8} {lzma_s:>8} {str(br):>8} {str(zs):>8} {bz:>8} {g:>8} {g:>8}")

print(f"\nbrotli: {'YES' if HAS_BROTLI else 'NO'} | zstd: {'YES' if HAS_ZSTD else 'NO'}")
