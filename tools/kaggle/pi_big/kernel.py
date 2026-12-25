# Kaggle kernel: большие π (10M+) — нормальность и поиск совпадений
# Запуск: kaggle kernels push -p tools/kaggle/pi_big
# Результаты: kaggle kernels output templard/pi-big-experiments -p out/

import json
import math
import time
from collections import defaultdict

t_start = time.time()

try:
    import gmpy2
except ImportError:
    import subprocess
    subprocess.check_call(["pip", "install", "-q", "gmpy2"])
    import gmpy2

from gmpy2 import const_pi, floor, mpz

N_HEX = 10_000_000          # 10M hex-цифр π
N_DEC = 1_000_000           # 1M десятичных (для проверки нормальности)


def pi_hex(n):
    gmpy2.get_context().precision = 4 * n + 256
    v = floor((const_pi() - 3) * mpz(16) ** n)
    return mpz(v).digits(16).rjust(n, "0")


def pi_dec(n):
    gmpy2.get_context().precision = int(3.3219 * n) + 256
    v = floor((const_pi() - 3) * mpz(10) ** n)
    return mpz(v).digits(10).rjust(n, "0")


def chi2_uniform(s, alphabet):
    n = len(s)
    cnt = {c: 0 for c in alphabet}
    for ch in s:
        if ch in cnt:
            cnt[ch] += 1
    exp = n / len(alphabet)
    chi = sum((cnt[c] - exp) ** 2 / exp for c in alphabet)
    return chi, len(alphabet) - 1, cnt


def greedy_len_hist(dh, pi, idx, min_hex=4):
    """Greedy longest match; возвращает гистограмму длин (hex-символы)."""
    n = len(dh)
    i = 0
    hist = defaultdict(int)
    matched = 0
    while i + 4 <= n:
        ps = idx.get(dh[i:i + 4])
        if not ps:
            i += 2
            continue
        best = 0
        for p in ps:
            l = 4
            while i + l < n and p + l < len(pi) and dh[i + l] == pi[p + l] and l < 32:
                l += 1
            if l > best:
                best = l
        best -= best % 2
        if best >= min_hex:
            hist[best] += 1
            matched += best // 2
            i += best
        else:
            i += 2
    return dict(hist), matched


def build_index(pi, k=4):
    idx = defaultdict(list)
    for i in range(len(pi) - k + 1):
        idx[pi[i:i + k]].append(i)
    return idx


def main():
    report = {"time": {}, "normality": {}, "search": {}, "theory": {}}

    # ---------- 1. генерация π
    t0 = time.time()
    h = pi_hex(N_HEX)
    report["time"]["pi_hex"] = round(time.time() - t0, 2)
    report["pi_hex_head"] = h[:64]

    t0 = time.time()
    d = pi_dec(N_DEC)
    report["time"]["pi_dec"] = round(time.time() - t0, 2)
    report["pi_dec_head"] = d[:64]

    # ---------- 2. нормальность
    chi, dof, cnt = chi2_uniform(h, "0123456789abcdef")
    report["normality"]["hex_10M"] = {"chi2": round(chi, 1), "dof": dof,
                                     "chi2_per_dof": round(chi / dof, 3),
                                     "counts": cnt}
    chi, dof, cnt = chi2_uniform(d, "0123456789")
    report["normality"]["dec_1M"] = {"chi2": round(chi, 1), "dof": dof,
                                    "chi2_per_dof": round(chi / dof, 3),
                                    "counts": cnt}
    # пары hex-цифр
    pairs = defaultdict(int)
    for i in range(len(h) - 1):
        pairs[h[i:i + 2]] += 1
    exp = (len(h) - 1) / 256
    chi_pairs = sum((v - exp) ** 2 / exp for v in pairs.values())
    report["normality"]["hex_pairs_10M"] = {
        "chi2": round(chi_pairs, 1), "dof": 255,
        "chi2_per_dof": round(chi_pairs / 255, 3),
        "distinct_pairs": len(pairs)}

    # ---------- 3. поиск совпадений на 10M hex-цифр
    t0 = time.time()
    idx = build_index(h)
    report["time"]["index_build"] = round(time.time() - t0, 2)
    report["index_keys"] = len(idx)
    report["index_avg_occ"] = round(N_HEX / max(len(idx), 1), 1)

    import random
    rnd = random.Random(42)
    datasets = {
        "random_64k": bytes(rnd.randrange(256) for _ in range(65536)),
        "lowent_64k": bytes(rnd.choice(b"0123456789") for _ in range(65536)),
        "text_64k": (b"The quick brown fox jumps over the lazy dog. " * 1500)[:65536],
    }

    C = math.log2(N_HEX) / 8
    report["C_bytes_per_ref"] = round(C, 3)

    for name, data in datasets.items():
        t0 = time.time()
        dh = data.hex()
        hist, matched = greedy_len_hist(dh, h, idx)
        saving = sum(max(0.0, (l / 2) - C) * c for l, c in hist.items())
        report["search"][name] = {
            "orig": len(data),
            "stretches": sum(hist.values()),
            "matched_bytes": matched,
            "coverage": round(matched / len(data), 4),
            "hist_hex_len": {str(k): v for k, v in sorted(hist.items())},
            "max_hex": max(hist) if hist else 0,
            "saving_bytes": round(saving, 1),
            "saving_pct": round(100 * saving / len(data), 3),
            "sec": round(time.time() - t0, 2),
        }

    # ---------- 4. теория: P(L) = 1-exp(-D/16^L)
    for L in (4, 6, 8, 10, 12):
        lam = N_HEX / (16 ** L)
        report["theory"][f"P_{L}_hex"] = round(1 - math.exp(-lam), 6)

    report["total_sec"] = round(time.time() - t_start, 1)
    with open("results.json", "w") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)

    print(json.dumps(report, indent=1, ensure_ascii=False)[:4000])


if __name__ == "__main__":
    main()
