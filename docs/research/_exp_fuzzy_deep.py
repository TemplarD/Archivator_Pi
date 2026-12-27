#!/usr/bin/env python3
"""Fuzzy-ссылки при глубоком D: данные = срез π с испорченными байтами.

Ссылка стоит ~log2(D) бит (позиция) + 8 бит (значение замены) + log2(L) (место) + 3 (обрамление).
Для D=50 МБ: 25.6 + 8 + 2.3 + 3 ≈ 39 бит. Покрываем 5 байт = 40 бит → на грани.
Считаем: сколько fuzzy-ссылок реально находится и что выходит по размеру архива.
"""
import sys
from pathlib import Path

import brotli
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d, v6c_fast as F  # noqa: E402
from utils.piarc_consts import NAMES  # noqa: E402

D = 50_000_000


def main():
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:D]
    buf = pi[:D]
    idx3 = F.build_index(buf, 3)

    rnd = np.random.default_rng(5)
    for n_flips in (0, 5, 20, 50):
        sl = bytearray(buf[30_000_000:30_000_000 + 4096])
        pos = rnd.choice(len(sl), size=n_flips, replace=False) if n_flips else []
        for p in pos:
            sl[int(p)] ^= 0xFF
        data = bytes(sl)

        # обычный (точный) поиск
        refs = F.find_refs_np(data, buf, idx3, D, k=3)
        blob = v6d.encode_refs(data, [buf], refs, near=D, tf_kind=0, tf_param=0,
                               const_id=NAMES.index("pi"))
        cov = sum(r[1] for r in refs)
        print(f"флипов={n_flips:3d}  orig={len(data)}  точный поиск: ссылок={len(refs):4d} "
              f"покрыто={cov:5d} ({100*cov/len(data):5.1f} %)  архив={len(blob):5d} Б  "
              f"brotli={len(brotli.compress(data, quality=11)):5d} Б")
        if n_flips:
            # 1) сколько байт осталось не покрыто (их и надо «спасать» fuzzy-ссылками)
            uncovered = len(data) - cov
            # 2) оценим выгоду fuzzy: каждая ссылка на 5 байт с 1 отличием стоит
            #    25.6 + 8 + log2(5) + 3 ≈ 39 бит против 40 бит данных
            cost_bits = 25.6 + 8 + 2.32 + 3
            print(f"           не покрыто байт={uncovered}  цена fuzzy-ссылки(5 Б)="
                  f"{cost_bits:.1f} бит vs 40 бит данных → выгода {40-cost_bits:+.1f} бит/ссылку")


if __name__ == "__main__":
    main()
