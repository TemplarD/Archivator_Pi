#!/usr/bin/env python3
"""Почему meta в v6d в 10 раз больше суммы gap+len? Проверяем на text_utf8."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d, v6c_fast as F  # noqa: E402
from utils.piarc_consts import NAMES, get_constant  # noqa: E402
from utils.range_coder import RangeEncoder, UIntModel, encode_uint  # noqa: E402
from collections import Counter


def main():
    data = (ROOT / "test_compare/text_utf8.txt").read_bytes()
    D = 250_000
    buf = get_constant("pi/2", D)[:D]
    idx = F.build_index(buf, 2)
    d = v6c.transform(data, v6c.TF_KINDS["xor"], 149)
    refs = F.find_refs_np(d, buf, idx, D, ref_cost=11.0, k=2, max_cands=4)
    print("ссылок:", len(refs), "uniq:", len(set(r[3] for r in refs)),
          "len:", Counter(r[1] for r in refs).most_common(6))
    blob = v6d.encode_refs(d, [buf], refs, near=D, tf_kind=1, tf_param=149,
                           const_id=NAMES.index("pi/2"))
    h = v6d.peek_header(blob)
    print("файл:", len(blob), "заголовок:", h)
    # своя оценка gap+len
    enc = RangeEncoder()
    m_gap, m_len = UIntModel(), UIntModel()
    prev = 0
    for off, ln, _dd, _p in refs:
        encode_uint(enc, m_gap, off - prev)
        encode_uint(enc, m_len, ln)
        prev = off + ln
    encode_uint(enc, m_gap, len(data) - prev)
    mine = enc.finish()
    print("моя оценка meta:", len(mine), "байт")
    gaps = Counter(r[0] - (refs[i - 1][0] + refs[i - 1][1]) for i, r in enumerate(refs) if i)
    print("топ gap:", gaps.most_common(6))


if __name__ == "__main__":
    main()
