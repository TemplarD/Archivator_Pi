#!/usr/bin/env python3
"""Verify PIARC roundtrip (LZMA single-stream fallback)."""
import lzma, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils.piarc_format import read_piarc

r = read_piarc("hybrid_test.piarc")
f = r["files"][0]
raw = b"".join(blk.get("backup_data") or b"" for blk in f["blocks"])
# monolithic LZMA stream
dec = lzma.decompress(raw)
orig = open("test_compare/text_utf8.txt", "rb").read()
print(f"decompressed: {len(dec)} | MATCH: {dec == orig}")
print(f"PIARC size: {os.path.getsize('hybrid_test.piarc')} bytes")
print(f"ratio: {len(orig) / os.path.getsize('hybrid_test.piarc'):.2f} x")
# baseline comparison
for name in ["text_utf8.txt"]:
    z = os.path.getsize(f"test_compare/_arch/{name}.zip")
    z7 = os.path.getsize(f"test_compare/_arch/{name}.7z")
    print(f"  baseline: zip={z} 7z={z7} piarc={os.path.getsize('hybrid_test.piarc')}")
