#!/usr/bin/env python3
"""Проводник в деле: обучение на срезах → предсказание top-k → сжатие только этих
конфигов против полного скана (размер и время).
"""
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d, v6c_fast as F  # noqa: E402
from ml.guide import Guide, DEFAULT_CFGS, features  # noqa: E402

D = 125_000


def build_dataset(pi, buf, idx, n=200):
    rnd = np.random.default_rng(1)
    pool = [f for f in ("text_utf8.txt", "text_repeated.txt", "low_entropy.bin",
                        "random.bin", "long_repeat.bin")]
    samples = []
    for i in range(n):
        if i % 5 < 4:
            data = (ROOT / "test_compare" / pool[i % 5]).read_bytes()
            s = int(rnd.integers(0, max(1, len(data) - 1024)))
            sl = data[s:s + 1024]
        else:
            s = int(rnd.integers(0, len(pi) - 1024))
            sl = pi[s:s + 1024]
        sizes = []
        for kind, prm in DEFAULT_CFGS:
            d = v6c.transform(sl, v6c.TF_KINDS[kind], prm)
            refs = F.find_refs_np(d, buf, idx, D, k=3)
            sizes.append(len(v6d.encode_refs(d, [buf], refs, near=D,
                                             tf_kind=v6c.TF_KINDS[kind],
                                             tf_param=prm, const_id=0)))
        samples.append((sl, int(np.argmin(sizes))))
    return samples


def guide_compress(data, buf, idx, guide, k=8):
    """Сжать, перебрав только top-k конфигов проводника (по обоим тирам)."""
    cfgs = guide.predict(data, k=k) or DEFAULT_CFGS
    best = None
    for kind, prm in cfgs:
        d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
        for near in (D, D // 8):
            refs = F.find_refs_np(d, buf, idx, near, k=3)
            for blob in (v6c.encode_refs(d, [buf], refs, near=near,
                                         tf_kind=v6c.TF_KINDS[kind], tf_param=prm,
                                         const_id=0),
                         v6d.encode_refs(d, [buf], refs, near=near,
                                         tf_kind=v6c.TF_KINDS[kind], tf_param=prm,
                                         const_id=0)):
                if best is None or len(blob) < len(best[0]):
                    best = (blob, kind, prm, near)
    return best


def main():
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:500_000]
    buf, idx = pi[:D], None
    idx = F.build_index(buf, 3)
    t0 = time.time()
    samples = build_dataset(pi, buf, idx)
    print(f"датасет: {len(samples)} срезов за {time.time()-t0:.1f} с")

    n_tr = int(len(samples) * 0.8)
    g = Guide()
    acc = g.train(samples[:n_tr], epochs=60)
    print(f"обучение: точность на train (top-1) = {100*acc:.1f} %")
    g.save()
    ok_hold = sum(1 for d, i in samples[n_tr:] if i in
                  [DEFAULT_CFGS.index(c) for c in (g.predict(d, 5) or [])])
    print(f"top-5 на отложенных: {100*ok_hold/len(samples[n_tr:]):.1f} % "
          f"({len(samples[n_tr:])} примеров)")

    # полный скан для сравнения: 64 конфига × 2 тира
    for f in ("text_utf8.txt", "text_repeated.txt"):
        data = (ROOT / "test_compare" / f).read_bytes()
        t1 = time.time()
        full = None
        for kind, prm in DEFAULT_CFGS:
            d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
            for near in (D, D // 8):
                refs = F.find_refs_np(d, buf, idx, near, k=3)
                for blob in (v6c.encode_refs(d, [buf], refs, near=near,
                                             tf_kind=v6c.TF_KINDS[kind],
                                             tf_param=prm, const_id=0),
                             v6d.encode_refs(d, [buf], refs, near=near,
                                             tf_kind=v6c.TF_KINDS[kind],
                                             tf_param=prm, const_id=0)):
                    if full is None or len(blob) < len(full[0]):
                        full = (blob, kind, prm, near)
        t_full = time.time() - t1
        t1 = time.time()
        gd = guide_compress(data, buf, idx, g, k=8)
        t_gd = time.time() - t1
        print(f"{f:20s} полный скан: {len(full[0]):6d} Б за {t_full:5.1f} с | "
              f"проводник top-8: {len(gd[0]):6d} Б за {t_gd:5.1f} с | "
              f"разница {len(gd[0])-len(full[0]):+5d} Б, "
              f"ускорение ×{t_full/max(t_gd,1e-6):.1f}")


if __name__ == "__main__":
    main()
