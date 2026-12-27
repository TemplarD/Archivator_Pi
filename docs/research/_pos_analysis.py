#!/usr/bin/env python3
"""Структура позиций ссылок: есть ли что кодировать дешевле, чем log2(D) бит."""
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, v6c_fast as F  # noqa: E402
from utils.piarc_consts import get_constant  # noqa: E402

CFG = {
    "long_repeat.bin": ("2pi", 250_000, 250_000, "add", 45),
    "text_utf8.txt": ("ln2", 250_000, 31_250, "xor", 60),
    "text_repeated.txt": ("pi", 125_000, 15_625, "add", 162),
}


def main():
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:500_000]
    for f, (cname, D, near, kind, prm) in CFG.items():
        data = (ROOT / "test_compare" / f).read_bytes()
        buf = pi[:D] if cname == "pi" else get_constant(cname, D)[:D]
        idx = F.build_index(buf)
        d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
        refs = F.find_refs_np(d, buf, idx, near)
        pos = [r[3] for r in refs]
        ln = [r[1] for r in refs]
        deltas = [pos[i] - pos[i - 1] for i in range(1, len(pos))]
        print(f"{f}: ссылок={len(refs)} уник.позиций={len(set(pos))} "
              f"len={Counter(ln).most_common(4)}")
        print(f"   позиции: min={min(pos)} max={max(pos)} log2(D)={math.log2(D):.2f} "
              f"delta=0:{sum(1 for x in deltas if x == 0)} "
              f"|delta|<16:{sum(1 for x in deltas if abs(x) < 16)}/{len(deltas)}")
        cp = Counter(pos)
        cd = Counter(deltas)
        hp = -sum(v / len(pos) * math.log2(v / len(pos)) for v in cp.values())
        hd = -sum(v / len(deltas) * math.log2(v / len(deltas)) for v in cd.values())
        print(f"   H(позиция)={hp:.2f} бит, H(delta)={hd:.2f} бит "
              f"(равномерная модель = {math.log2(D):.2f})")
        # сколько бит даст арифметическое кодирование позиций вместо ceil(log2 D)
        bits_now = len(pos) * math.ceil(math.log2(D))
        bits_arith = len(pos) * math.log2(D)
        print(f"   позиции сейчас {bits_now/8:.0f} Б, арифм. {bits_arith/8:.0f} Б "
              f"(экономия {(bits_now-bits_arith)/8:.1f} Б)")


if __name__ == "__main__":
    main()
