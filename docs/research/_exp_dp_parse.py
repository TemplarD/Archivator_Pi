#!/usr/bin/env python3
"""Полный перебор вариантов покрытия (DP) vs жадный разбор + статистика склейки ссылок."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_v6c import TF_KINDS, index3, transform, encode_refs, decode  # noqa: E402
from utils.piarc_consts import get_constant  # noqa: E402
from utils import v6c_fast as F  # noqa: E402
from utils.piarc_dp import all_matches, _parse  # noqa: E402

CFG = {
    "text_utf8.txt": ("ln2", 250_000, 8, "xor", 60),
    "long_repeat.bin": ("2pi", 250_000, 1, "add", 45),
    "text_repeated.txt": ("pi", 125_000, 8, "add", 162),
    "low_entropy.bin": ("sqrt2", 250_000, 8, "add", 8),
}


def main():
    pi_hex = (ROOT / "data" / "pi_storage" / "pi_hex_100000000.txt").read_text().strip()
    print(f"{'файл':20s} {'orig':>7s} {'жадно':>7s} {'DP':>7s} {'Δ':>6s} "
          f"{'ссылок жад/DP':>14s} {'склейка':>8s} {'MATCH':>6s}")
    for f, (cname, D, nearf, kind, prm) in CFG.items():
        data = (ROOT / "test_compare" / f).read_bytes()
        buf = bytes.fromhex(pi_hex[:2 * D])[:D] if cname == "pi" \
            else get_constant(cname, D)[:D]
        near = D // nearf
        idx = F.build_index(buf)
        d = transform(data, TF_KINDS[kind], prm)

        g = F.find_refs_np(d, buf, idx, near)
        gblob = encode_refs(d, [buf], g, near=near, tf_kind=TF_KINDS[kind], tf_param=prm)
        assert decode(gblob, [buf]) == data

        m = all_matches(d, buf, idx)
        refs, cost_bytes = _parse(m, len(d), near, D)
        dblob = encode_refs(d, [buf], refs, near=near, tf_kind=TF_KINDS[kind], tf_param=prm)
        assert decode(dblob, [buf]) == data

        # склейка: сколько ссылок продолжает предыдущую в π (pos == prev_pos + prev_len)
        cont = 0
        for k in range(1, len(refs)):
            _o, _l, _i, p = refs[k]
            po, pl, _pi, pp = refs[k - 1]
            if p == pp + pl:
                cont += 1
        share = 100 * cont / max(len(refs) - 1, 1)
        print(f"{f:20s} {len(data):7d} {len(gblob):7d} {len(dblob):7d} "
              f"{len(dblob)-len(gblob):+6d} {len(g):7d}/{len(refs):<6d} "
              f"{share:7.1f}% {'OK':>6s}")


if __name__ == "__main__":
    main()
