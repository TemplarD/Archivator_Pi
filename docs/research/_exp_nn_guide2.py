#!/usr/bin/env python3
"""Проводник с классами (константа, вид, prm): расширенный набор конфигов.

Классы: константы {π, 2π} × {xor, add} × prm 0..255 шаг 16 → 64 класса.
Данные: срезы тестовых файлов и срезов π. Метка — лучший архив (полный перебор).
"""
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d, v6c_fast as F  # noqa: E402
from utils.piarc_consts import get_constant, NAMES  # noqa: E402
from ml.guide import Guide  # noqa: E402

D = 125_000
CONSTS = ("pi", "2pi")
KINDS = ("xor", "add")
PRMS = list(range(0, 256, 16))
CFGS = [(c, k, p) for c in CONSTS for k in KINDS for p in PRMS]


def main():
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:500_000]
    bufs = {"pi": pi[:D], "2pi": get_constant("2pi", D)[:D]}
    idxs = {c: F.build_index(b, 3) for c, b in bufs.items()}
    rnd = np.random.default_rng(3)

    files = ["text_utf8.txt", "text_repeated.txt", "long_repeat.bin", "low_entropy.bin"]
    samples = []
    t0 = time.time()
    for i in range(140):
        if i % 4 < 3:
            data = (ROOT / "test_compare" / files[i % 4]).read_bytes()
            s = int(rnd.integers(0, max(1, len(data) - 1024)))
            sl = data[s:s + 1024]
        else:
            s = int(rnd.integers(0, len(pi) - 1024))
            sl = pi[s:s + 1024]
        sizes = []
        for cname, kind, prm in CFGS:
            buf, idx = bufs[cname], idxs[cname]
            d = v6c.transform(sl, v6c.TF_KINDS[kind], prm)
            refs = F.find_refs_np(d, buf, idx, D, k=3)
            sizes.append(len(v6d.encode_refs(d, [buf], refs, near=D,
                                            tf_kind=v6c.TF_KINDS[kind],
                                            tf_param=prm,
                                            const_id=NAMES.index(cname))))
        samples.append((sl, int(np.argmin(sizes))))
    print(f"датасет: {len(samples)} срезов × {len(CFGS)} классов за {time.time()-t0:.1f} с")

    n_tr = int(len(samples) * 0.8)
    g = Guide(cfgs=[(None, k, p) for _c, k, p in CFGS], weights=None)
    acc = g.train(samples[:n_tr], epochs=80)
    hold = samples[n_tr:]
    idx_of = {(k, p): i for i, (_c, k, p) in enumerate(CFGS)}
    top5 = sum(1 for d, i in hold
               if i in [idx_of[(a[1], a[2])] for a in (g.predict(d, 5) or [])])
    print(f"top-1 train = {100*acc:.1f} %   top-5 holdout = {100*top5/max(len(hold),1):.1f} %")
    classes = sorted(set(i for _d, i in hold))
    print(f"  (random: top-1 {100/len(CFGS):.1f} %, top-5 {500/len(CFGS):.1f} %; "
          f"классов в holdout: {len(classes)})")


if __name__ == "__main__":
    main()
