#!/usr/bin/env python3
"""
Final benchmark: PIARC v2.2 (adaptive) vs 7z/brotli/zstd/bzip2/gzip on all files.
Reports ratio + π-gain (PIARC_size - best_precompress_size).
"""
import sys, os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pi_generator.pi_generator import PiGenerator
from src.hybrid_compress import hybrid_v2

pg = PiGenerator("data/pi_storage")
files = [
    ("test_compare/text_repeated.txt", 227),   # 7z
    ("test_compare/low_entropy.bin", 462),
    ("test_compare/random.bin", 8134),
    ("test_compare/long_repeat.bin", 209),
    ("test_compare/text_utf8.txt", 222),
]
# baseline best-precompress (из _codec_bench)
pre_sizes = {"text_repeated.txt":52, "low_entropy.bin":218, "random.bin":8004,
             "long_repeat.bin":17, "text_utf8.txt":57}

print(f"{'file':<22} {'orig':>8} {'7z':>6} {'best-pre':>8} {'PIARC':>6} {'π-gain':>7} {'ratio':>6}")
print("─" * 75)
for fn, z7 in files:
    data = open(fn, "rb").read()
    _, ratio, gain = hybrid_v2(data, pg, pi_precision=1000000, num_workers=4)
    # suppress prints: monkeypatch
    piarc_sz = os.path.getsize("hybrid_test.piarc")
    name = Path(fn).name
    print(f"{name:<22} {len(data):>8} {z7:>6} {pre_sizes[name]:>8} {piarc_sz:>6} {gain:>+7d} {ratio:>5.1f}x")
