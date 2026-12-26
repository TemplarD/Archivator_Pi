# Kaggle kernel: 100M hex-цифр π — генерация, нормальность, статистика поиска.
# Запуск: kaggle kernels push -p tools/kaggle/pi_100m

import json
import math
import time
import numpy as np

t_start = time.time()

try:
    import gmpy2
except ImportError:
    import subprocess
    subprocess.check_call(["pip", "install", "-q", "gmpy2"])
    import gmpy2

from gmpy2 import const_pi, floor, mpz

N_HEX = 100_000_000


def pi_hex(n):
    gmpy2.get_context().precision = 4 * n + 1024
    v = floor((const_pi() - 3) * mpz(16) ** n)
    return mpz(v).digits(16).rjust(n, "0")


def main():
    rep = {"time": {}}

    t0 = time.time()
    h = pi_hex(N_HEX)
    rep["time"]["gen_100M_hex"] = round(time.time() - t0, 1)
    rep["head"] = h[:64]
    rep["len"] = len(h)
    with open("pi_hex_100M.txt", "w") as f:
        f.write(h)

    # ---- нормальность
    lut = np.zeros(256, dtype=np.uint8)
    for i, ch in enumerate(b"0123456789abcdef"):
        lut[ch] = i
    nib = lut[np.frombuffer(h.encode(), dtype=np.uint8)]
    cnt = np.bincount(nib, minlength=16)
    exp = len(nib) / 16
    chi = float(((cnt - exp) ** 2 / exp).sum())
    rep["normality"] = {"hex_100M_chi2": round(chi, 1), "dof": 15,
                        "chi2_per_dof": round(chi / 15, 4),
                        "counts": cnt.tolist()}

    # пары hex-цифр
    codes = (nib[:-3].astype(np.uint32) << 12) | \
            (nib[1:-2].astype(np.uint32) << 8) | \
            (nib[2:-1].astype(np.uint32) << 4) | \
            nib[3:].astype(np.uint32)
    p2 = (nib[:-1].astype(np.uint32) << 4) | nib[1:].astype(np.uint32)
    pc = np.bincount(p2, minlength=256)
    exp2 = len(p2) / 256
    chi2p = float(((pc - exp2) ** 2 / exp2).sum())
    rep["normality"]["pairs_100M"] = {"chi2": round(chi2p, 1), "dof": 255,
                                      "chi2_per_dof": round(chi2p / 255, 4),
                                      "distinct_pairs": int((pc > 0).sum())}
    del p2, pc

    # ---- статистика поиска на синтетике (64 КБ)
    import random
    rnd = random.Random(42)
    datasets = {
        "random_64k": bytes(rnd.randrange(256) for _ in range(65536)),
        "lowent_64k": bytes(rnd.choice(b"0123456789") for _ in range(65536)),
        "text_64k": (b"The quick brown fox jumps over the lazy dog. " * 1500)[:65536],
    }
    C = math.log2(N_HEX) / 8
    rep["C_bytes_per_ref"] = round(C, 3)
    rep["search"] = {}

    for name, data in datasets.items():
        d = data.hex()
        dn = lut[np.frombuffer(d.encode(), dtype=np.uint8)]
        dcodes = (dn[:-3].astype(np.uint32) << 12) | \
                 (dn[1:-2].astype(np.uint32) << 8) | \
                 (dn[2:-1].astype(np.uint32) << 4) | dn[3:].astype(np.uint32)

        # маска нужных 4-граммов + подсчёт попаданий в π
        mask = np.zeros(65536, dtype=bool)
        mask[np.unique(dcodes)] = True
        sel = mask[codes]
        positions = np.flatnonzero(sel).astype(np.int64)
        pcs = codes[positions]
        order = np.argsort(pcs, kind="stable")
        spos = positions[order]
        scodes = pcs[order]
        bounds = np.searchsorted(scodes, np.arange(65537))

        def cand_positions(code):
            a, b = bounds[code], bounds[code + 1]
            return spos[a:b]

        # жадное расширение
        hist = {}
        used_bytes = 0
        i = 0
        n = len(d)
        while i + 4 <= n:
            key = int(d[i:i + 4], 16)
            if mask[key]:
                best = 0
                for p in cand_positions(key)[:512]:
                    p = int(p)
                    l = 4
                    while i + l < n and p + l < N_HEX and d[i + l] == h[p + l] and l < 32:
                        l += 1
                    if l > best:
                        best = l
                best -= best % 2
                if best >= 4:
                    hist[best] = hist.get(best, 0) + 1
                    used_bytes += best // 2
                    i += best
                    continue
            i += 2

        rep["search"][name] = {
            "orig": len(data),
            "candidate_4grams": int(mask.sum()),
            "pi_hits_4gram": int(positions.size),
            "stretches": sum(hist.values()),
            "matched_bytes": used_bytes,
            "hist_hex_len": {str(k): v for k, v in sorted(hist.items())},
            "max_hex": max(hist) if hist else 0,
            "sec": round(time.time() - t0, 1),
        }

    rep["time"]["total"] = round(time.time() - t_start, 1)
    with open("results_100M.json", "w") as f:
        json.dump(rep, f, indent=1)
    print(json.dumps(rep, indent=1)[:3000])


if __name__ == "__main__":
    main()
