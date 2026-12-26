"""Kaggle: масштабирование масок на больших π (10M цифр).

Считает π в трёх алфавитах (decimal 10M, hex 10M, base-26 2M) и измеряет:
  A) покрытие алфавитных масок (цифры/буквы) и экономику с учётом битмапа;
  B) позиционные маски (страйд) на «текстовом» корпусе;
  C) типичную длину матча при D=10M.
Результат: /kaggle/working/results_masks.json
"""
import json
import math
import time

import numpy as np

try:
    import gmpy2
except ImportError:                     # на Kaggle gmpy2 не предустановлен
    import subprocess
    subprocess.check_call(["pip", "install", "-q", "gmpy2"])
    import gmpy2

N_DEC = 10_000_000
N_HEX = 10_000_000
N_B26 = 2_000_000


def h2(p):
    if p <= 0 or p >= 1:
        return 0.0
    return -(p * math.log2(p) + (1 - p) * math.log2(1 - p))


def ng_codes(buf: bytes, k):
    a = np.frombuffer(buf, dtype=np.uint8).astype(np.uint64)
    m = len(a) - k + 1
    c = a[:m].copy()
    for j in range(1, k):
        c = (c << 8) | a[j:m + j]
    return c


def build_index(buf: bytes, k):
    c = ng_codes(buf, k)
    order = np.argsort(c, kind="stable")
    return c[order], order.astype(np.int64)


def scan(sub: bytes, buf: bytes, k, index, cost_bits, framing=3.0):
    sc, sp = index
    n, D = len(sub), len(buf)
    if n < k:
        return 0, 0, 0
    dc = ng_codes(sub, k)
    left = np.searchsorted(sc, dc, "left")
    right = np.searchsorted(sc, dc, "right")
    i = refs = cov = maxl = 0
    while i + k <= n:
        a, b = int(left[i]), int(right[i])
        if b <= a:
            i += 1
            continue
        best_l, best_p = 0, -1
        for p in sp[a:min(b, a + 16)]:
            p = int(p)
            l = k
            while i + l < n and p + l < D and sub[i + l] == buf[p + l]:
                l += 1
            if l > best_l:
                best_l, best_p = l, p
        if 8 * best_l > cost_bits + framing:
            refs += 1
            cov += best_l
            maxl = max(maxl, best_l)
            i += best_l
        else:
            i += 1
    return refs, cov, maxl


def main():
    t0 = time.time()
    out = {}
    gmpy2.get_context().precision = int(N_DEC * 3.33) + 512
    pi = gmpy2.const_pi()
    scale = gmpy2.mpz(10) ** (N_DEC + 20)
    frac = int((pi - 3) * scale)
    dec = str(frac)[:N_DEC].encode()
    out["pi_dec_sec"] = round(time.time() - t0, 1)

    t1 = time.time()
    hexd = gmpy2.mpz(int(str(frac)[:N_HEX + 5])).digits(16)[:N_HEX].encode()
    out["pi_hex_sec"] = round(time.time() - t1, 1)

    t2 = time.time()
    b26 = gmpy2.mpz(int(str(frac)[:N_B26 + 5])).digits(26)[:N_B26]
    abc = "abcdefghijklmnop"
    letters = "".join(chr(ord('a') + "0123456789abcdefghijklmnop".index(c)) for c in b26)
    b26b = letters.encode()
    out["pi_b26_sec"] = round(time.time() - t2, 1)

    rng = np.random.default_rng(7)
    digit_corpus = bytes(rng.integers(0, 10, 50_000) + 48)
    letter_corpus = bytes(rng.integers(0, 26, 50_000) + 97)

    res = {}
    lg = math.log2(N_DEC)
    idx = build_index(dec, 6)
    r, c, ml = scan(digit_corpus, dec, 6, idx, lg)
    res["digits_10M_k6"] = {"refs": r, "covered": c, "max_len": ml,
                            "share": round(c / len(digit_corpus), 4),
                            "bitmap_B": round(len(digit_corpus) * h2(0.039) / 8)}
    lg26 = math.log2(len(b26b))
    idx = build_index(b26b, 5)
    r, c, ml = scan(letter_corpus, b26b, 5, idx, lg26)
    res["letters_b26_2M_k5"] = {"refs": r, "covered": c, "max_len": ml,
                               "share": round(c / len(letter_corpus), 4)}

    # B) страйды на «тексте» (слова из словаря, как в реальных текстах)
    vocab = [bytes(rng.integers(97, 123, rng.integers(3, 9))) for _ in range(300)]
    text = b" ".join(vocab[int(x)] for x in rng.integers(0, 300, 4000))
    hexbuf = hexd
    idx3 = build_index(hexbuf[:1_000_000], 3)
    base = scan(text, hexbuf[:1_000_000], 3, idx3, math.log2(1_000_000) + 3)
    stride = {}
    for m in (2, 3, 4):
        best = None
        for off in range(m):
            sub = text[off::m]
            rr, cc, _ = scan(sub, hexbuf[:1_000_000], 3, idx3, math.log2(1_000_000) + 3)
            arch = len(text) - cc + rr * (math.log2(1_000_000) + 3) / 8
            if best is None or arch < best[0]:
                best = (arch, m, off, rr, cc)
        stride[f"m{m}"] = {"off": best[2], "refs": best[3], "covered": best[4],
                           "archive": round(best[0])}
    res["stride_text"] = {"contiguous": {"refs": base[0], "covered": base[1],
                                        "archive": round(len(text) - base[1]
                                                         + base[0] * (math.log2(1_000_000) + 3) / 8)},
                          "strides": stride, "text_len": len(text)}
    out["results"] = res
    out["total_sec"] = round(time.time() - t0, 1)
    with open("/kaggle/working/results_masks.json", "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
