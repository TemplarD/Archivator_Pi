#!/usr/bin/env python3
"""Цена ссылки в v6d: поиск всё ещё отбирает матчи по старой цене (18–25 бит),
хотя в v6d ссылка стоит ~1 Б (индекс в таблице + gap/len). Пробуем разные ref_cost."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d, v6c_fast as F  # noqa: E402
from utils.piarc_consts import NAMES, get_constant  # noqa: E402

CFG = {
    "long_repeat.bin": ("2pi", 250_000, 250_000, "add", 45),
    "text_utf8.txt": ("ln2", 125_000, 15_625, "add", 43),
    "text_repeated.txt": ("pi", 125_000, 15_625, "add", 162),
    "low_entropy.bin": ("sqrt2", 250_000, 250_000, "xor", 16),
}
COSTS = [None, 14, 10, 6, 3]


def main():
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:500_000]
    costs = COSTS
    print(f"{'файл':20s} {'ref_cost':>9s} {'ссылок':>7s} {'покр':>7s} {'uniq':>6s} "
          f"{'архив':>7s} {'%':>7s} {'rt':>5s}")
    for f, (cname, D, near, kind, prm) in CFG.items():
        data = (ROOT / "test_compare" / f).read_bytes()
        buf = pi[:D] if cname == "pi" else get_constant(cname, D)[:D]
        idx = F.build_index(buf)
        d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
        for c in costs:
            refs = F.find_refs_np(d, buf, idx, near, ref_cost=c)
            blob = v6d.encode_refs(d, [buf], refs, near=near,
                                   tf_kind=v6c.TF_KINDS[kind], tf_param=prm,
                                   const_id=NAMES.index(cname))
            ok = v6d.decode(blob, [buf]) == data
            h = v6d.peek_header(blob)
            cov = sum(r[1] for r in refs)
            print(f"{f:20s} {str(c):>9s} {len(refs):7d} {cov/len(data):7.1%} "
                  f"{h['n_uniq']:6d} {len(blob):7d} "
                  f"{100*(len(data)-len(blob))/len(data):+7.2f} {str(ok):>5s}")
        print()


if __name__ == "__main__":
    main()
