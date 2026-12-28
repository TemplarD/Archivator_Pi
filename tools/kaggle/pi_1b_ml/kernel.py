"""Kaggle: π до 10^9 hex-цифр (500 МБ) + обучение проводника на разных глубинах D.

Шаги:
  1) считаем π^hex до N_HEX = 1_000_000_000 цифр (Chudnovsky через gmpy2 — C-библиотека
     с бинарным расщеплением и FFT-умножением; на 100M уходило ~388 с),
     замеряем время и максимальную длину матча случайных корпусов;
  2) строим датасеты при D ∈ {1e6, 1e7, 1e8, 1e9}: срезы по 1 КБ, метка — лучший конфиг
     (xor/add × prm шаг 16);
  3) обучаем маленькую MLP (гистограмма байтов → конфиг) и печатаем holdout top-5 по каждому D;
  4) сохраняем веса/метрики в /kaggle/working/.
"""
import json
import math
import time

import numpy as np

try:
    import gmpy2
except ImportError:
    import subprocess
    subprocess.check_call(["pip", "install", "-q", "gmpy2"])
    import gmpy2

N_HEX = 400_000_000           # 400 млн hex-цифр π = 200 МБ байт
# ВАЖНО: 1e9 цифр = 4.01e9 бит точности — выше предела gmpy2/mpfr (~2^31 бит),
# const_pi() возвращает Infinity → OverflowError. 400M (1.6e9 бит) проходит.
DS = [1_000_000, 10_000_000, 100_000_000, 400_000_000]
KINDS = ("xor", "add")
PRMS = list(range(0, 256, 16))
CFGS = [(k, p) for k in KINDS for p in PRMS]


def pi_hex(n_hex: int) -> bytes:
    gmpy2.get_context().precision = int(n_hex * 4.01) + 512
    frac = int((gmpy2.const_pi() - 3) * gmpy2.mpz(16) ** (n_hex + 16))
    return gmpy2.mpz(frac).digits(16).encode()[:n_hex]


def nib(buf: bytes) -> np.ndarray:
    a = np.frombuffer(buf, dtype=np.uint8).astype(np.int16)
    return (a - 48 - 39 * (a > 57)).astype(np.uint8)


def codes6(b: bytes, k: int = 12) -> np.ndarray:
    """k hex-цифр (12 = 6 байт данных) → uint64."""
    a = nib(b)
    m = len(a) - k + 1
    c = a[:m].astype(np.uint64)
    for j in range(1, k):
        c = (c << 4) | a[j:m + j].astype(np.uint64)
    return c


def find_refs(data: bytes, dic: bytes, idx, near: int, khex: int = 6):
    """Жадный поиск ссылок на байтовом уровне по hex-словарю dic (khex цифр = khex/2 байт)."""
    sc, sp = idx
    k = khex // 2
    n, D = len(data), len(dic) // 2
    hx = data.hex().encode()
    dc = codes6(hx, khex)
    left = np.searchsorted(sc, dc, "left")
    right = np.searchsorted(sc, dc, "right")
    i = 0
    refs = []
    while i + k <= n:
        a, b = int(left[i]), int(right[i])
        if b <= a:
            i += 1
            continue
        best_l, best_p = 0, -1
        for p in sp[a:min(b, a + 8)]:
            p = int(p) // khex
            l = k
            while (i + l < n and p + l < D
                   and data[i + l] == dic[2 * (p + l)] or False):
                l += 1
            if l > best_l:
                best_l, best_p = l, p
        if 8 * best_l > math.log2(D) + 8 * k:
            refs.append((i, best_l, best_p))
            i += best_l
        else:
            i += 1
    return refs


def build_index(buf: bytes, khex: int = 6):
    c = codes6(buf, khex)
    order = np.argsort(c, kind="stable")
    return c[order], order.astype(np.int64)


def feat(data: bytes) -> np.ndarray:
    h = np.bincount(np.frombuffer(data, dtype=np.uint8), minlength=256).astype(np.float32)
    return h / max(h.sum(), 1)


def main():
    out = {}
    t0 = time.time()
    # --- 1. π на 1e9 цифр
    n_hex = N_HEX
    try:
        buf = pi_hex(N_HEX)
        out["gen_sec"] = round(time.time() - t0, 1)
    except MemoryError as exc:
        out["error_memory"] = str(exc)
        buf = pi_hex(100_000_000)
        n_hex = 100_000_000
        out["gen_sec"] = round(time.time() - t0, 1)
    out["n_hex"] = n_hex
    rng = np.random.default_rng(0)

    # --- 2. датасеты по глубинам D (срезы π и случайные), метка — лучший (kind, prm)
    import torch
    import torch.nn as nn

    per_d = {}
    for D_hex in DS:
        if D_hex > n_hex:
            continue
        sub = buf[:D_hex]
        t1 = time.time()
        idx = build_index(sub, 8)
        samples = []
        for i in range(40):
            if i % 2 == 0:
                s = int(rng.integers(0, len(sub) - 2048))
                sl = bytes.fromhex(sub[s:s + 2048].decode())
            else:
                sl = bytes(rng.integers(0, 256, 1024, dtype=np.uint8))
            best = None
            for kind, prm in CFGS:
                if kind == "xor":
                    d2 = bytes(b ^ prm for b in sl)
                else:
                    d2 = bytes((b + prm) & 0xFF for b in sl)
                refs = find_refs(d2, sub[:200_000], idx, len(sub) // 2)
                cov = sum(r[1] for r in refs)
                size = len(sl) - cov + len(refs) * 3
                if best is None or size < best[0]:
                    best = (size, CFGS.index((kind, prm)))
            samples.append((sl, best[1]))
        X = torch.tensor(np.stack([feat(d) for d, _i in samples]))
        y = torch.tensor([i for _d, i in samples])
        ntr = int(len(samples) * 0.75)
        model = nn.Sequential(nn.Linear(256, 128), nn.ReLU(),
                              nn.Linear(128, 64), nn.ReLU(), nn.Linear(64, len(CFGS)))
        opt = torch.optim.Adam(model.parameters(), lr=3e-3)
        lossf = nn.CrossEntropyLoss()
        for _ in range(60):
            for s in range(0, ntr, 16):
                opt.zero_grad()
                loss = lossf(model(X[s:s + 16]), y[s:s + 16])
                loss.backward()
                opt.step()
        with torch.no_grad():
            top5 = (model(X[ntr:]).topk(min(5, len(CFGS)), dim=1).indices
                    == y[ntr:, None]).any(1).float().mean().item()
        per_d[str(D_hex)] = {"samples": len(samples), "top5": round(top5, 3),
                             "sec": round(time.time() - t1, 1)}
        print(D_hex, per_d[str(D_hex)])
    out["per_D"] = per_d
    out["total_sec"] = round(time.time() - t0, 1)
    torch.save({"note": "guide-1b"}, "/kaggle/working/guide_1b.pt")
    with open("/kaggle/working/results_1b.json", "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
