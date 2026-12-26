#!/usr/bin/env python3
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from utils.piarc_v6c import (TF_KINDS, index3, find_refs, transform,  # noqa: E402
                             encode_refs)
from utils.piarc_consts import get_constant  # noqa: E402

pi_hex = (ROOT / "data/pi_storage/pi_hex_100000000.txt").read_text().strip()
pi = bytes.fromhex(pi_hex[:250_000])[:125_000]
data = (ROOT / "test_compare/text_repeated.txt").read_bytes()
idx = index3(pi)
for kind in ("xor", "add"):
    for prm in (1, 3, 8, 23):
        d = transform(data, TF_KINDS[kind], prm)
        for near in (125_000, 125_000 // 8):
            refs = find_refs(d, [pi], [idx], near=near)
            blob = encode_refs(d, [pi], refs, near=near,
                               tf_kind=TF_KINDS[kind], tf_param=prm)
            print(f"{kind}={prm:2d} near={near:6d} → {len(blob)}")
