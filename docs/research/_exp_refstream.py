#!/usr/bin/env python3
"""Поток ссылок v6d сам по себе сжимаем? (LZ по последовательности (gap, len, idx)).

Если ref-поток периодичен, его можно кодировать как «повтор предыдущего участка» —
это последний крупный резерв: после дедупликации meta занимает 90–96 % архива.
"""
import sys
from pathlib import Path

import brotli
import zstandard as zstd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d, v6c_fast as F  # noqa: E402
from utils.piarc_consts import NAMES, get_constant  # noqa: E402

CFG = {
    "text_utf8.txt": ("pi/2", 250_000, "xor", 149, 2),
    "text_repeated.txt": ("sqrt2", 250_000, "add", 10, 2),
    "low_entropy.bin": ("sqrt2", 250_000, "xor", 144, 2),
    "long_repeat.bin": ("2pi", 250_000, "add", 45, 3),
}


def main():
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:500_000]
    zc = zstd.ZstdCompressor(level=19)
    print(f"{'файл':20s} {'архив':>7s} {'meta':>6s} {'ссылок':>7s} {'uniq':>5s} "
          f"{'ref-поток':>10s} {'zstd':>6s} {'brotli':>7s} {'период':>7s}")
    for f, (cname, D, kind, prm, k) in CFG.items():
        data = (ROOT / "test_compare" / f).read_bytes()
        buf = pi[:D] if cname == "pi" else get_constant(cname, D)[:D]
        idx = F.build_index(buf, k)
        d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
        refs = F.find_refs_np(d, buf, idx, D, ref_cost=None if k == 3 else 11.0,
                              k=k, max_cands=24 if k == 3 else 4)
        blob = v6d.encode_refs(d, [buf], refs, near=D, tf_kind=v6c.TF_KINDS[kind],
                               tf_param=prm, const_id=NAMES.index(cname))
        h = v6d.peek_header(blob)
        # сам ref-поток как байты (gap, len, idx)
        stream = bytearray()
        prev = 0
        cnt = {}
        for _o, _l, _dd, p in refs:
            cnt[p] = cnt.get(p, 0) + 1
        uniq = [x for x, _c in sorted(cnt.items(), key=lambda t: -t[1])]
        io = {x: i for i, x in enumerate(uniq)}
        for off, ln, _dd, p in refs:
            stream += bytes((min(off - prev, 255), ln, io[p]))
            prev = off + ln
        st = bytes(stream)
        # период ищем по индексам (третий байт)
        idxs = st[2::3]
        per = 0
        for p in range(1, min(len(idxs) // 2, 8192)):
            if idxs[p:p + 64] == idxs[:64] and idxs[p:2 * p] == idxs[:p]:
                per = p
                break
        print(f"{f:20s} {len(blob):7d} {h['n_refs']*0 + len(blob):7d} "
              f"{h['n_refs']:7d} {h['n_uniq']:5d} {len(st):10d} "
              f"{len(zc.compress(st)):6d} {len(brotli.compress(st, quality=11)):7d} "
              f"{per:7d}")


if __name__ == "__main__":
    main()
