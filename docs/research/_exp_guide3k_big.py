#!/usr/bin/env python3
"""Большой датасет (1000 срезов) для проводника на 192 классах (8 констант × 3 вида × 8 prm).

Датасет пишется в data/ml/guide_dataset_big.jsonl (признаки + метка-конфиг),
веса — data/ml/guide192.pt (перезаписывают прежние, обученные на 96 срезах).
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d, v6c_fast as F  # noqa: E402
from utils.piarc_consts import NAMES, get_constant  # noqa: E402
from ml.guide import Guide, ML_DIR, features  # noqa: E402

D = 125_000
N_SAMPLES = 1000
PRMS_BA = list(range(0, 256, 32))
PRMS_MUL = [p + 1 for p in range(0, 256, 32)]
CFGS = ([(c, "xor", p) for c in NAMES for p in PRMS_BA]
        + [(c, "add", p) for c in NAMES for p in PRMS_BA]
        + [(c, "mul", p) for c in NAMES for p in PRMS_MUL])


def main():
    n_samples = int(sys.argv[1]) if len(sys.argv) > 1 else N_SAMPLES
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:500_000]
    bufs, idxs = {}, {}
    for c in NAMES:
        buf = pi[:D] if c == "pi" else get_constant(c, D)[:D]
        bufs[c] = buf
        idxs[c] = F.build_index(buf, 3)

    rnd = np.random.default_rng(23)
    files = ["text_utf8.txt", "text_repeated.txt", "long_repeat.bin", "low_entropy.bin"]
    samples, rows, t0 = [], [], time.time()
    for i in range(n_samples):
        kind_src = i % 5
        if kind_src < 4:                      # 80 % — срезы тестовых файлов
            data = (ROOT / "test_compare" / files[kind_src]).read_bytes()
            s = int(rnd.integers(0, max(1, len(data) - 512)))
            sl = data[s:s + 512]
        else:                                 # 20 % — срезы π (и производные трансформации)
            s = int(rnd.integers(0, len(pi) - 512))
            sl = pi[s:s + 512]
        sizes = []
        for cname, kind, prm in CFGS:
            buf, idx = bufs[cname], idxs[cname]
            d = v6c.transform(sl, v6c.TF_KINDS[kind], prm)
            refs = F.find_refs_np(d, buf, idx, D, k=3)
            sizes.append(len(v6d.encode_refs(d, [buf], refs, near=D,
                                            tf_kind=v6c.TF_KINDS[kind],
                                            tf_param=prm,
                                            const_id=NAMES.index(cname))))
        best = int(np.argmin(sizes))
        samples.append((sl, best))
        rows.append({"hist": [round(float(x), 6) for x in features(sl)],
                     "cfg": CFGS[best]})
    print(f"датасет: {n_samples} срезов × {len(CFGS)} классов за {time.time()-t0:.1f} с")

    ML_DIR.mkdir(parents=True, exist_ok=True)
    with open(ML_DIR / "guide_dataset_big.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")

    n_tr = int(len(samples) * 0.8)
    g = Guide(cfgs=CFGS, weights=None)
    acc = g.train(samples[:n_tr], epochs=60)
    hold = samples[n_tr:]
    idx_of = {c: i for i, c in enumerate(CFGS)}
    top5 = sum(1 for d, i in hold
               if i in [idx_of[tuple(a)] for a in (g.predict(d, 5) or [])])
    kinds_hold = [CFGS[i][1] for _d, i in hold]
    print(f"top-1 train = {100*acc:.1f} %   top-5 holdout = {100*top5/max(len(hold),1):.1f} %")
    print(f"  random: top-1 {100/len(CFGS):.2f} %, top-5 {500/len(CFGS):.2f} %; "
          f"классы в holdout: mul={kinds_hold.count('mul')}/{len(kinds_hold)}")
    g.save(ML_DIR / "guide192.pt")
    (ML_DIR / "guide192_cfgs.json").write_text(json.dumps({"cfgs": CFGS, "d": D}),
                                               encoding="utf-8")
    print(f"веса перезаписаны: {ML_DIR/'guide192.pt'}")


if __name__ == "__main__":
    main()
