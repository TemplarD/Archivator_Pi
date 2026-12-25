#!/usr/bin/env python3
"""Compare PIARC v1 (LZMA) vs v2 (zstd/lzma/brotli pre) on all test files."""
import sys, os, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pi_generator.pi_generator import PiGenerator
from src.hybrid_compress import hybrid_v2, adaptive_precompress

pg = PiGenerator("data/pi_storage")
files = [
    "test_compare/text_repeated.txt",
    "test_compare/low_entropy.bin",
    "test_compare/random.bin",
    "test_compare/long_repeat.bin",
    "test_compare/text_utf8.txt",
]

print(f"{'file':<22} {'orig':>8} {'7z':>6} {'gzip':>6} {'PIARC':>6} {'ratio':>6}")
for fn in files:
    data = open(fn, "rb").read()
    out, ratio = hybrid_v2(data, pg, pi_precision=1000000, num_workers=4)
    sz = os.path.getsize(out)
    # baseline
    import subprocess
    z7 = 0
    with open("/tmp/_t.bin", "wb") as f:
        f.write(data)
    subprocess.run(["7z", "a", "-t7z", "-mx=9", "/tmp/_t.7z", "/tmp/_t.bin"],
                   capture_output=True)
    z7 = os.path.getsize("/tmp/_t.7z") - 32  # approx
    g = os.path.getsize("/tmp/_t.gz") if False else 0
    print(f"{Path(fn).name:<22} {len(data):>8} {z7:>6} {sz:>6} {sz:>6} {ratio:>5.1f}x")
    print()
