#!/usr/bin/env python3
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from utils.piarc_v6c import (TF_KINDS, index3, find_refs, transform,  # noqa: E402
                             encode_refs)
from utils import v6c_fast as F  # noqa: E402

pi_hex = (ROOT / "data/pi_storage/pi_hex_100000000.txt").read_text().strip()
buf = bytes.fromhex(pi_hex[:250_000])[:125_000]
data = (ROOT / "test_compare/text_repeated.txt").read_bytes()
idx_dict = index3(buf)
idx_np = F.build_index(buf)
for kind, prm in (("add", 162), ("add", 160), ("add", 57)):
    d = transform(data, TF_KINDS[kind], prm)
    r1 = find_refs(d, [buf], [idx_dict], near=buf.__len__() // 8)
    r2 = F.find_refs_np(d, buf, idx_np, buf.__len__() // 8)
    b1 = encode_refs(d, [buf], r1, near=len(buf) // 8, tf_kind=TF_KINDS[kind], tf_param=prm)
    b2 = encode_refs(d, [buf], r2, near=len(buf) // 8, tf_kind=TF_KINDS[kind], tf_param=prm)
    print(f"{kind}={prm}: dict refs={len(r1)} size={len(b1)} | numpy refs={len(r2)} size={len(b2)}")
