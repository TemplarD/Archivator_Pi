#!/usr/bin/env python3
"""Нейросеть как проводник поиска: по статистике данных предсказать лучшую
трансформацию (kind, prm), чтобы не перебирать все 256×2 вариантов.

Данные: 240 случайных срезов по 1 КБ (тестовые файлы + случайные + срезы π).
Кандидаты: константа π, D=125k, near=D, kind ∈ {xor, add}, prm cam step 2 (32 значения)
→ 64 класса. Метка = конфиг с минимальным архивом (полный перебор, честно).
Признаки: нормированная гистограмма байтов (256).
Модель: MLP 256→128→64 (torch, CPU). Сравнение с random и с «всегда лучший класс».
"""
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d, v6c_fast as F  # noqa: E402
from utils.piarc_consts import NAMES  # noqa: E402

D = 125_000
PRMS = list(range(0, 64, 2))
CFGS = [(k, p) for k in ("xor", "add") for p in PRMS]


def make_slices(pi, rnd):
    out = []
    for f in ("text_utf8.txt", "text_repeated.txt", "low_entropy.bin", "random.bin"):
        data = (ROOT / "test_compare" / f).read_bytes()
        for _ in range(40):
            s = int(rnd.integers(0, max(1, len(data) - 1024)))
            out.append(data[s:s + 1024])
    for _ in range(40):
        out.append(bytes(int(x) for x in rnd.integers(0, 256, 1024)))
    for _ in range(40):
        s = int(rnd.integers(0, len(pi) - 1024))
        out.append(pi[s:s + 1024])
    return out


def main():
    rnd = np.random.default_rng(0)
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:500_000]
    buf = pi[:D]
    idx = F.build_index(buf, 3)
    t0 = time.time()
    slices = make_slices(pi, rnd)
    labels, feats = [], []
    for s in slices:
        sizes = []
        for kind, prm in CFGS:
            d = v6c.transform(s, v6c.TF_KINDS[kind], prm)
            refs = F.find_refs_np(d, buf, idx, D, k=3)
            sizes.append(len(v6d.encode_refs(d, [buf], refs, near=D,
                                             tf_kind=v6c.TF_KINDS[kind],
                                             tf_param=prm, const_id=0)))
        labels.append(int(np.argmin(sizes)))
        h = np.bincount(np.frombuffer(s, dtype=np.uint8), minlength=256).astype(np.float32)
        feats.append(h / h.sum())
    print(f"датасет: {len(slices)} срезов × {len(CFGS)} конфигов = "
          f"{len(slices)*len(CFGS)} кодирований за {time.time()-t0:.1f} с")
    X = torch.tensor(np.array(feats))
    y = torch.tensor(labels)
    n_tr = int(len(slices) * 0.8)
    perm = torch.randperm(len(slices))
    Xtr, ytr = X[perm[:n_tr]], y[perm[:n_tr]]
    Xte, yte = X[perm[n_tr:]], y[perm[n_tr:]]

    model = nn.Sequential(nn.Linear(256, 128), nn.ReLU(),
                          nn.Linear(128, 64), nn.ReLU(), nn.Linear(64, len(CFGS)))
    opt = torch.optim.Adam(model.parameters(), lr=3e-3)
    lossf = nn.CrossEntropyLoss()
    for ep in range(60):
        for i in range(0, len(Xtr), 32):
            opt.zero_grad()
            loss = lossf(model(Xtr[i:i + 32]), ytr[i:i + 32])
            loss.backward()
            opt.step()
    with torch.no_grad():
        logits = model(Xte)
        top1 = (logits.argmax(1) == yte).float().mean().item()
        top5 = (logits.topk(5, dim=1).indices == yte[:, None]).any(1).float().mean().item()
    maj = torch.bincount(ytr, minlength=len(CFGS)).argmax().item()
    maj_acc = (yte == maj).float().mean().item()
    print(f"тест: {len(yte)} срезов")
    print(f"  top-1 = {100*top1:5.1f} %   top-5 = {100*top5:5.1f} %")
    print(f"  random baseline: top-1 = {100/len(CFGS):5.1f} %  "
          f"top-5 = {500/len(CFGS):5.1f} %")
    print(f"  «всегда самый частый класс» ({CFGS[maj]}): {100*maj_acc:5.1f} %")


if __name__ == "__main__":
    main()
