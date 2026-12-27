#!/usr/bin/env python3
"""Профиль v6d-архива: таблица позиций / meta (gap, len, индекс) / литералы."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d, v6c_fast as F  # noqa: E402
from utils.piarc_consts import NAMES, get_constant  # noqa: E402
from utils.range_coder import (RangeDecoder, RangeEncoder, UIntModel,  # noqa: E402
                               decode_uint, encode_uint)

CFG = {
    "long_repeat.bin": ("2pi", 250_000, 250_000, "add", 45, 3),
    "text_utf8.txt": ("pi/2", 250_000, 250_000, "xor", 149, 2),
    "text_repeated.txt": ("sqrt2", 250_000, 250_000, "add", 10, 2),
    "low_entropy.bin": ("sqrt2", 250_000, 250_000, "xor", 144, 2),
}


def main():
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:500_000]
    print(f"{'файл':20s} {'orig':>7s} {'архив':>7s} {'hdr':>4s} {'табл':>5s} {'meta':>6s} "
          f"{'лит':>7s} {'ссылок':>7s} {'uniq':>5s} {'meta/сс':>8s} "
          f"{'gap':>5s} {'len':>5s} {'idx':>5s}")
    for f, (cname, D, near, kind, prm, k) in CFG.items():
        data = (ROOT / "test_compare" / f).read_bytes()
        buf = pi[:D] if cname == "pi" else get_constant(cname, D)[:D]
        idx = F.build_index(buf, k)
        d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
        refs = F.find_refs_np(d, buf, idx, near, ref_cost=None if k == 3 else 11.0,
                              k=k, max_cands=24 if k == 3 else 4)
        blob = v6d.encode_refs(d, [buf], refs, near=near,
                               tf_kind=v6c.TF_KINDS[kind], tf_param=prm,
                               const_id=NAMES.index(cname))
        h = v6d.peek_header(blob)
        assert v6d.decode(blob, [buf]) == data

        # разбор: заголовок / таблица / meta / литералы
        from utils.piarc_v6c import _rv
        p = len(v6d.MAGIC)
        for _ in range(5):
            _v, p = _rv(blob, p)
        p += 4
        full_bits = max(1, (D - 1).bit_length())
        tbl = 0
        if h["dedup"]:
            n_uniq, p = _rv(blob, p)
            tbl = (n_uniq * full_bits + 7) // 8
            p += tbl
        meta_len, p = _rv(blob, p)
        matched = sum(r[1] for r in refs)
        literals = len(data) - matched
        hdr = p - (len(v6d.MAGIC))
        _meta = blob[p:p + meta_len]

        # стоимость потоков по отдельности
        e_gap, e_len, e_idx = RangeEncoder(), RangeEncoder(), RangeEncoder()
        m_gap, m_len = UIntModel(), UIntModel()
        probs = [1024] * max(1, h["n_uniq"] - 1)
        cnt = {}
        for _o, _l, _d, pp in refs:
            cnt[pp] = cnt.get(pp, 0) + 1
        uniq = [x for x, _c in sorted(cnt.items(), key=lambda t: -t[1])]
        idx_of = {x: i for i, x in enumerate(uniq)}
        prev = 0
        for off, ln, _d2, pp in refs:
            encode_uint(e_gap, m_gap, off - prev)
            encode_uint(e_len, m_len, ln)
            if h["n_uniq"] > 1:
                i2 = idx_of[pp]
                for j in range(min(i2, len(probs))):
                    e_idx.encode_bit(probs, j, 1)
                if i2 < len(probs):
                    e_idx.encode_bit(probs, i2, 0)
            prev = off + ln
        encode_uint(e_gap, m_gap, len(data) - prev)
        print(f"{f:20s} {len(data):7d} {len(blob):7d} {hdr:4d} {tbl:5d} {meta_len:6d} "
              f"{literals:7d} {len(refs):7d} {h['n_uniq']:5d} "
              f"{8*meta_len/max(len(refs),1):8.2f} "
              f"{len(e_gap.finish()):5d} {len(e_len.finish()):5d} "
              f"{len(e_idx.finish()) if h['n_uniq'] > 1 else 0:5d}")


if __name__ == "__main__":
    main()
