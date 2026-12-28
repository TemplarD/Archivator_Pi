#!/usr/bin/env python3
"""Датасет по всем 8 константам и переучивание проводника (классы const × kind × prm).

Классы: 8 констант × {xor, add} × prm 0..255 шаг 32 → 128 классов.
Срезы: тестовые файлы + срезы π. Метка — лучший архив (полный перебор по этим классам).
"""
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d, v6c_fast as F  # noqa: E402
from utils.piarc_consts import NAMES, get_constant  # noqa: E402
from ml.guide import Guide  # noqa: E402

D = 125_000
KINDS = ("xor", "add")
PRMS = list(range(0, 256, 32))
CFGS = [(c, k, p) for c in NAMES for k in KINDS for p in PRMS]


def main():
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:500_000]
    bufs, idxs = {}, {}
    for c in NAMES:
        buf = pi[:D] if c == "pi" else get_constant(c, D)[:D]
        bufs[c] = buf
        idxs[c] = F.build_index(buf, 3)
    rnd = np.random.default_rng(11)
    files = ["text_utf8.txt", "text_repeated.txt", "long_repeat.bin", "low_entropy.bin"]
    samples, t0 = [], time.time()
    for i in range(96):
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
    g = Guide(cfgs=[(c, k, p) for c, k, p in CFGS], weights=None)
    acc = g.train(samples[:n_tr], epochs=80)
    hold = samples[n_tr:]
    idx_of = {(c, k, p): i for i, (c, k, p) in enumerate(CFGS)}
    top5 = sum(1 for d, i in hold
               if i in [idx_of[(a[0], a[1], a[2])] for a in (g.predict(d, 5) or [])])
    print(f"top-1 train = {100*acc:.1f} %   top-5 holdout = {100*top5/max(len(hold),1):.1f} %")
    print(f"  (random: top-1 {100/len(CFGS):.1f} %, top-5 {500/len(CFGS):.1f} %)")
    # сохраняем веса: их подхватит Guide(weights=...) и прунер piarc_parallel
    from ml.guide import ML_DIR
    ML_DIR.mkdir(parents=True, exist_ok=True)
    wp = ML_DIR / f"guide128.pt"
    saved = g.save(wp)
    print(f"веса: {wp} ({'сохранено' if saved else 'НЕ сохранено'}), классов={len(CFGS)}")
    with open(ML_DIR / "guide128_cfgs.json", "w", encoding="utf-8") as f:
        import json
        json.dump({"cfgs": CFGS, "d": D}, f)


if __name__ == "__main__":
    main()
