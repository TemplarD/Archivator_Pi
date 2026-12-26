#!/usr/bin/env python3
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from utils.piarc_auto import compress_best, decompress_best  # noqa: E402

pi_hex = (ROOT / "data/pi_storage/pi_hex_100000000.txt").read_text().strip()
pi_bytes = bytes.fromhex(pi_hex[:1_000_000])
for f in ("text_repeated.txt", "text_utf8.txt"):
    data = (ROOT / "test_compare" / f).read_bytes()
    blob, info = compress_best(data, pi_bytes)
    ok = decompress_best(blob, pi_bytes) == data
    print(f"{f:20s} {len(data)} → {len(blob)} ({100*(len(data)-len(blob))/len(data):+.2f}%) "
          f"{info} MATCH={ok}")
