#!/usr/bin/env python3
"""Маски: ищем в π не подряд идущие байты, а выбранные по маске.

Три семейства:
  A. позиционные маски (страйд): data[r::m] — берём каждый m-й байт;
  B. spaced seeds: паттерн из 3 байт на смещениях (0,a,b) (байт в промежутке не проверяем);
  C. алфавитные маски: выбираем символы из подмножества (цифры / hex / буквы) и ищем
     подпоследовательность в π, записанном В ТОМ ЖЕ АЛФАВИТЕ (π по основанию 10/16/26):
     чем меньше алфавит, тем выше вероятность совпадения.

Экономика: ссылка стоит log2(D)+3 бит, покрывает L байт = 8L бит.
Для C ещё платим за битмап «какие позиции выбраны»: n·H2(p) бит.
"""
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PI_DIR = ROOT / "data" / "pi_storage"
FILES = ["text_utf8.txt", "text_repeated.txt", "long_repeat.bin", "low_entropy.bin"]
FRAMING = 3.0


def h2(p: float) -> float:
    if p <= 0 or p >= 1:
        return 0.0
    return -(p * math.log2(p) + (1 - p) * math.log2(1 - p))


def ng_codes(buf: bytes, k: int) -> np.ndarray:
    a = np.frombuffer(buf, dtype=np.uint8).astype(np.uint64)
    c = a[:len(a) - k + 1].copy()
    for j in range(1, k):
        c = (c << 8) | a[j:len(a) - k + 1 + j]
    return c


def build_ng_index(buf: bytes, k: int):
    c = ng_codes(buf, k)
    order = np.argsort(c, kind="stable")
    return c[order], order.astype(np.int64)


def greedy_matches(sub: bytes, buf: bytes, k: int, index, min_len: int, cost_bits: float):
    sc, sp = index
    n, D = len(sub), len(buf)
    if n < k:
        return 0, 0
    dc = ng_codes(sub, k)
    left = np.searchsorted(sc, dc, "left")
    right = np.searchsorted(sc, dc, "right")
    i = 0
    n_refs = n_cov = 0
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
        if best_l >= min_len and 8 * best_l > cost_bits + FRAMING:
            n_refs += 1
            n_cov += best_l
            i += best_l
        else:
            i += 1
    return n_refs, n_cov


def main():
    pi_bytes = bytes.fromhex((PI_DIR / "pi_hex_1000000.txt").read_text().strip())[:250_000]
    pi_dec = (PI_DIR / "pi_1000000_digits.txt").read_text().strip().encode()[:1_000_000]
    # π по основанию 26 → буквы a..z
    try:
        import gmpy2
        with gmpy2.local_context(precision=int(1_000_000 * 4.71) + 128):
            pi = gmpy2.const_pi()
            n_dec = 1_000_000
            scaled = int((pi - 3) * gmpy2.mpz(10) ** (n_dec + 20))
            # переводим 1e6 десятичных цифр в base26
            b26 = gmpy2.mpz(str(scaled)[:n_dec]).digits(26)
        pi_b26_cache = PI_DIR / "pi_b26_1000000.txt"
        pi_b26_cache.write_text(b26)
    except Exception as exc:                                     # noqa: BLE001
        print("base26 fail:", exc)
        b26 = ""
    pi_b26 = b26[:1_000_000].encode()

    idx_hex3 = build_ng_index(pi_bytes, 3)
    print("=== A. Позиционные маски (страйд), π-байты D=250k, паттерн 3 байта ===")
    print(f"{'файл':20s} {'маска':>10s} {'ссылок':>8s} {'покрыто':>9s} {'цена':>7s} {'нетто':>8s}")
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        n = len(data)
        base_refs, base_cov = greedy_matches(data, pi_bytes, 3, idx_hex3, 3, 18)
        print(f"{f:20s} {'подряд':>10s} {base_refs:8d} {base_cov:9d} "
              f"{base_refs*21/8:7.0f} {base_cov - base_refs*21/8:+8.0f}")
        for m in (2, 3, 4):
            for r in range(m):
                sub = data[r::m]
                refs, cov = greedy_matches(sub, pi_bytes, 3, idx_hex3, 3, 18)
                # покрытые байты в исходном файле: cov байт подпоследовательности + наследуем
                # только выбранные; декодеру нужна маска (шаг/смещение) — она в заголовке
                net = cov - refs * 21 / 8
                print(f"{'':20s} {f'{m}/{r}':>10s} {refs:8d} {cov:9d} "
                      f"{refs*21/8:7.0f} {net:+8.0f}")

    print("\n=== B. Spaced seeds: паттерн (0,a,b) на π-байтах, D=250k ===")
    print(f"{'файл':20s} {'маска':>8s} {'ссылок':>8s} {'покрыто':>9s} {'нетто':>8s}")
    for f in FILES[:3]:
        data = (ROOT / "test_compare" / f).read_bytes()
        for (a, b) in ((1, 2), (1, 3), (2, 3), (1, 4), (2, 5)):
            pat = bytes(data)  # для каждого i берём data[i], data[i+a], data[i+b]
            arr = np.frombuffer(data, dtype=np.uint8).astype(np.uint32)
            n = len(data) - b
            key = (arr[:n] << 16) | (arr[a:a + n] << 8) | arr[b:b + n]
            pb = np.frombuffer(pi_bytes, dtype=np.uint8).astype(np.uint32)
            m = len(pi_bytes) - b
            pk = (pb[:m] << 16) | (pb[a:a + m] << 8) | pb[b:b + m]
            order = np.argsort(pk, kind="stable")
            pk, po = pk[order], order
            left = np.searchsorted(pk, key, "left")
            right = np.searchsorted(pk, key, "right")
            refs = int((right > left).sum())
            cov = refs * 3
            print(f"{f:20s} {f'0,{a},{b}':>8s} {refs:8d} {cov:9d} {cov - refs*21/8:+8.0f}")

    print("\n=== C. Алфавитные маски: подпоследовательность × π в том же алфавите ===")
    pi_hex_txt = (PI_DIR / "pi_hex_1000000.txt").read_text().strip()[:1_000_000]
    cases = [
        ("digits 0-9", set(b"0123456789"), pi_dec, 6, math.log2(len(pi_dec)),
         lambda b: b),
        ("hex a-f", set(b"0123456789abcdefABCDEF"), pi_hex_txt.encode(), 4,
         math.log2(1_000_000), lambda b: (b | 0x20) if 65 <= b <= 70 else b),
        ("letters a-z", set(range(ord('a'), ord('z') + 1)), pi_b26, 5,
         math.log2(max(len(pi_b26), 2)), lambda b: b),
    ]
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        n = len(data)
        for cname, alpha, buf, k, lg, norm in cases:
            sel = bytes(norm(b) for b in data if b in alpha)
            if len(sel) < 64:
                continue
            idx = build_ng_index(buf, k)
            refs, cov = greedy_matches(sel, buf, k, idx, k, lg)
            p = len(sel) / n
            bm = n * h2(p) / 8
            gross = cov - refs * (lg + FRAMING) / 8
            net = gross - bm - 1
            print(f"{f:20s} {cname:12s} p={p:5.1%} подпосл={len(sel):6d} ссылок={refs:5d} "
                  f"покрыто={cov:6d} битмап={bm:6.0f}Б нетто={net:+7.0f}Б "
                  f"({100*net/n:+.2f}% файла)")


if __name__ == "__main__":
    main()
