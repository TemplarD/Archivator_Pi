#!/usr/bin/env python3
"""Свип D для v6c (байтовый словарь): растёт ли выигрыш с ростом словаря?

Профиль архива показал: у text_utf8/low_entropy литералы занимают 83–92 %, то есть
файл покрыт матчами лишь на 8–25 %. Удвоение D удваивает число матчей, а цену
ссылки повышает всего на 1 бит — проверяем на реальных замерах.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c  # noqa: E402
from utils import v6c_fast as F  # noqa: E402
from utils.piarc_consts import NAMES, get_constant  # noqa: E402

CFG = {
    "text_utf8.txt": ("ln2", "xor", 60),
    "text_repeated.txt": ("pi", "add", 162),
    "low_entropy.bin": ("sqrt2", "add", 8),
    "long_repeat.bin": ("2pi", "add", 45),
}
DS = [125_000, 250_000, 500_000, 1_000_000, 2_000_000]


def main():
    pi_hex = (ROOT / "data" / "pi_storage" / "pi_hex_100000000.txt").read_text().strip()
    pi_all = bytes.fromhex(pi_hex)
    print(f"{'файл':20s} {'D':>9s} {'near':>9s} {'ссылок':>7s} {'покр':>6s} "
          f"{'архив':>7s} {'%':>7s}")
    for f, (cname, kind, prm) in CFG.items():
        data = (ROOT / "test_compare" / f).read_bytes()
        d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
        best = None
        for D in DS:
            try:
                buf = pi_all[:D] if cname == "pi" else get_constant(cname, D)[:D]
            except Exception as exc:                             # noqa: BLE001
                print(f"{'':20s} {D:9d}  константа недоступна: {exc}")
                break
            if len(buf) < D:
                break
            idx = F.build_index(buf)
            for near in (D, D // 8):
                refs = F.find_refs_np(d, buf, idx, near)
                blob = v6c.encode_refs(d, [buf], refs, near=near,
                                       tf_kind=v6c.TF_KINDS[kind], tf_param=prm,
                                       const_id=NAMES.index(cname))
                cov = sum(r[1] for r in refs)
                mark = ""
                if best is None or len(blob) < best:
                    best = len(blob)
                    mark = " ←"
                print(f"{f:20s} {D:9d} {near:9d} {len(refs):7d} {cov/len(data):6.1%} "
                      f"{len(blob):7d} {100*(len(data)-len(blob))/len(data):+7.2f}{mark}")


if __name__ == "__main__":
    main()
