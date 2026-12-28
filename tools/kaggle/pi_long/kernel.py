"""Kaggle: поиск ДЛИННЫХ последовательностей в π (вплоть до всего файла).

Вопрос: при каком D (числе hex-цифр π) в π встречается подстрока длины L?
Теория: P ≈ D / 16^L.
  L=8  (4 Б)  → D=10^6: 10^6/4.3e9 ≈ 0.02 %
  L=12 (6 Б)  → D=10^7: 10^7/2.8e14 ≈ 0
То есть длинные матчи возможны ТОЛЬКО если данные сами порождены π.
Проверяем замером: (а) случайные корпуса — максимальная длина матча;
(б) корпуса-срезы π (разные позиции) — должна находиться целиком.
Плюс: сколько времени стоит генерация π на ходу (Chudnovsky) для D=10M и 100M.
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

N_HEX = 100_000_000          # 100M hex-цифр π = 50 МБ байт


def pi_hex_bytes(n_hex: int) -> bytes:
    gmpy2.get_context().precision = int(n_hex * 4.01) + 256
    pi = gmpy2.const_pi()
    frac = int((pi - 3) * gmpy2.mpz(16) ** (n_hex + 8))
    return gmpy2.mpz(frac).digits(16).encode()[:n_hex]


def nibbles(buf: bytes) -> np.ndarray:
    """hex-символы → полубайты (0..15)."""
    a = np.frombuffer(buf, dtype=np.uint8).astype(np.int16)
    return (a - 48 - 39 * (a > 57)).astype(np.uint64)


def build_index(buf: bytes, k: int = 8):
    """Индекс k-граммов (k=8 hex-символов = 4 байта данных)."""
    a = nibbles(buf)
    m = len(a) - k + 1
    c = a[:m].copy()
    for j in range(1, k):
        c = (c << 4) | a[j:m + j]
    order = np.argsort(c, kind="stable")
    return c[order], order.astype(np.int64)


def longest_match(needle_hex: bytes, buf: bytes, index, k: int = 8) -> int:
    sc, sp = index
    a = np.frombuffer(needle_hex, dtype=np.uint8)
    n = len(a)
    if n < k:
        return 0
    code = np.uint64(0)
    for j in range(k):
        code = (code << 4) | np.uint64(a[j] - 48 - 39 * (a[j] > 57))
    lo = int(np.searchsorted(sc, code, "left"))
    hi = int(np.searchsorted(sc, code, "right"))
    best = 0
    for p in sp[lo:min(hi, lo + 8)]:
        p = int(p)
        l = k
        while p + l < len(buf) and l < n and buf[p + l] == needle_hex[l]:
            l += 1
        best = max(best, l)
    return best


def main():
    t0 = time.time()
    buf = pi_hex_bytes(N_HEX)
    gen = time.time() - t0
    t1 = time.time()
    idx = build_index(buf, 8)
    build = time.time() - t1
    rng = np.random.default_rng(0)
    out = {"n_hex": N_HEX, "gen_sec": round(gen, 1), "index_sec": round(build, 1),
           "cases": {}}

    # (а) случайный «файл» 4 КБ (hex-строка) — какой максимальный матч в π длиной 100M
    rnd_hex = bytes(rng.integers(48, 58, 4096) + rng.integers(0, 6, 4096) * 39)
    t2 = time.time()
    lm = longest_match(rnd_hex, buf, idx, 8)
    out["cases"]["random_hex_4k"] = {"max_match_hex": lm,
                                     "expect_D_over_16L": math.log10(N_HEX / 16 ** lm),
                                     "sec": round(time.time() - t2, 2)}

    # (б) корпус — срез π с позиции 30M (должен найтись целиком)
    sl = buf[30_000_000:30_000_000 + 4096]
    t2 = time.time()
    lm2 = longest_match(sl, buf, idx, 8)
    out["cases"]["pi_slice_4k"] = {"max_match_hex": lm2, "of_len": len(sl),
                                   "sec": round(time.time() - t2, 2)}

    # (в) срез с xor-«шифром» (в hex: инверсия цифр) — точный поиск не найдёт
    sl_x = bytes(57 - (c - 48) + 48 for c in sl)
    t2 = time.time()
    lm3 = longest_match(sl_x, buf, idx, 8)
    out["cases"]["pi_slice_4k_xor"] = {"max_match_hex": lm3,
                                      "sec": round(time.time() - t2, 2)}

    # (г) стоимость генерации π на ходу (для поиска без хранения всего π)
    t2 = time.time()
    _ = pi_hex_bytes(10_000_000)
    out["cases"]["gen_10M_sec"] = round(time.time() - t2, 1)
    out["total_sec"] = round(time.time() - t0, 1)
    with open("/kaggle/working/results_long.json", "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
