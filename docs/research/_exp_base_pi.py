#!/usr/bin/env python3
"""π-система счисления: перевод файла в основание π (цифры 0..3).

Вопрос: даёт ли это выигрыш? Считаем:
  * сколько π-цифр нужно для файла из n байт: L ≈ 8n / log2(π) = 4.845·n;
  * эмпирическую энтропию цифр H(цифра) и сколько бит нужно на файл;
  * что даёт упаковка цифр (2 бита на цифру) и поиск ссылок в π по упакованным цифрам.
Вывод информационной теории: H(цифра) должна равняться log2(π) = 1.6515 бит, тогда
L·H = 8n — ровно столько же, сколько в двоичной записи. Проверяем, так ли это.
"""
import math
import sys
from collections import Counter
from pathlib import Path

import gmpy2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def base_pi_digits(n: int, k: int) -> list[int]:
    """Жадное разложение целого n по основанию π (цифры 0..3)."""
    gmpy2.get_context().precision = max(1024, 8 * k + 512)
    pi = gmpy2.const_pi()
    rem = gmpy2.mpfr(n)
    kk = int(gmpy2.log(gmpy2.mpfr(n)) / gmpy2.log(pi))
    digits = []
    p = pi ** kk
    while kk >= 0:
        d = int(rem / p)
        d = 0 if d < 0 else min(d, 3)
        rem -= d * p
        digits.append(d)
        p /= pi
        kk -= 1
    return digits


def main():
    data = (ROOT / "test_compare" / "text_utf8.txt").read_bytes()[:512]
    n_bytes = len(data)
    N = int.from_bytes(data, "big")
    digits = base_pi_digits(N, n_bytes)
    cnt = Counter(digits)
    L = len(digits)
    H = -sum(c / L * math.log2(c / L) for c in cnt.values())
    print(f"файл: {n_bytes} байт = {8*n_bytes} бит")
    print(f"π-цифр в разложении: {L} (теория: 8n/log2(π) = {8*n_bytes/math.log2(math.pi):.1f})")
    print(f"распределение цифр: {dict(sorted(cnt.items()))}")
    print(f"H(цифра) = {H:.4f} бит; log2(π) = {math.log2(math.pi):.4f} бит")
    print(f"итого по энтропии: {L*H:.0f} бит против {8*n_bytes} бит исходника "
          f"({100*L*H/(8*n_bytes):.1f} %)")
    print(f"если писать 2 бита на цифру (без сжатия): {L*2} бит = "
          f"{100*L*2/(8*n_bytes):.1f} % исходника → хуже")

    # пробуем поиск ссылок в π по упакованным цифрам (по 2 бита) против ссылок по байтам
    from utils import v6c_fast as F, piarc_v6c as v6c, piarc_v6d as v6d
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_1000000.txt")
                       .read_text().strip())[:250_000]
    idx = F.build_index(pi, 3)

    packed = bytearray((L + 3) // 4)
    for i, d in enumerate(digits):
        packed[i // 4] |= (d & 3) << (2 * (i % 4))
    packed = bytes(packed)

    for name, blob in (("исходные байты", data), ("π-цифры (2 бита)", packed)):
        refs = F.find_refs_np(blob, pi, idx, len(pi), k=3)
        cov = sum(r[1] for r in refs)
        arch = len(v6d.encode_refs(blob, [pi], refs, near=len(pi), tf_kind=0,
                                   tf_param=0, const_id=0))
        print(f"  {name:20s} длина={len(blob):4d} ссылок={len(refs):4d} "
              f"покрыто={cov:4d} ({100*cov/len(blob):5.1f} %) архив={arch:5d} Б")


if __name__ == "__main__":
    main()
