#!/usr/bin/env python3
"""Два эксперимента:
  A) скан D для байтового словаря v6b (оптимум по размеру π);
  B) «99-ричная» система: переводим π и данные в base-99 и сжимаем теми же
     ссылками — проверяем, даёт ли большая база выигрыш.

Теория: ссылка стоит log2(D_base)/8 байт, а число «цифр» в большей базе меньше
(D_99 ≈ D_hex·log16/log99 = 0.603·D_hex) → цена ссылки падает на ~0.8 бита,
но и вероятность совпадения на цифру падает ровно настолько же (99^-k = 16^-(1.51k)).
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_v6b import encode as enc_b, decode as dec_b  # noqa: E402

PI_HEX_FILE = ROOT / "data" / "pi_storage" / "pi_hex_100000000.txt"


def to_base_digits(z: int, base: int, ndigits: int) -> bytes:
    """Цифры числа z в базе base (старшие первыми), значение < 256 на цифру."""
    out = bytearray(ndigits)
    for i in range(ndigits - 1, -1, -1):
        z, d = divmod(z, base)
        out[i] = d
    return bytes(out)


def frac_base(hex_digits: str, base: int):
    """Дробь 0.<hex_digits>₁₆ → цифры в базе base."""
    import gmpy2
    from gmpy2 import mpz
    D = len(hex_digits)
    import math
    nd = int(D * math.log(16) / math.log(base))
    z = mpz(hex_digits, 16)
    X = (z * mpz(base) ** nd) >> (4 * D)          # делим на 16^D
    return to_base_digits(int(X), base, nd)


def int_base(data: bytes, base: int):
    """Целое из байтов → цифры в базе base (без ведущих нулей фикс. длины)."""
    import math
    L = len(data)
    nd = int(L * 8 / math.log2(base))
    z = int.from_bytes(data, "big")
    X = (z * base ** nd) >> (8 * L)
    return to_base_digits(X, base, nd)


def scan_D():
    print("=== A. Скан D для байтового словаря v6b (xor16) ===")
    pi_hex = PI_HEX_FILE.read_text().strip()[:8_000_000]
    files = ["text_utf8.txt", "long_repeat.bin"]
    print(f"{'файл':18s} {'D байт':>10s} {'архив':>8s} {'orig':>7s} {'%':>7s}")
    for f in files:
        data = (ROOT / "test_compare" / f).read_bytes()
        for D_bytes in (250_000, 500_000, 1_000_000, 2_000_000, 4_000_000):
            pi = bytes.fromhex(pi_hex[:2 * D_bytes])
            blob = enc_b(data, pi, xor_keys=16)
            assert dec_b(blob, pi) == data
            print(f"{f:18s} {D_bytes:10,d} {len(blob):8d} {len(data):7d} "
                  f"{100*(len(data)-len(blob))/len(data):+7.2f}")


def base99_test():
    print("\n=== B. База 99 vs байты (text_utf8, D=1e6 hex-цифр) ===")
    pi_hex = PI_HEX_FILE.read_text().strip()[:1_000_000]
    data = (ROOT / "test_compare" / "text_utf8.txt").read_bytes()

    pi_b = bytes.fromhex(pi_hex)
    blob = enc_b(data, pi_b, xor_keys=16)
    assert dec_b(blob, pi_b) == data
    print(f"байты   : π={len(pi_b)} байт, data={len(data)} байт → архив {len(blob)} "
          f"({100*(len(data)-len(blob))/len(data):+.2f}%)")

    t0 = time.time()
    pi99 = frac_base(pi_hex, 99)
    d99 = int_base(data, 99)
    print(f"base-99 : π={len(pi99)} цифр, data={len(d99)} цифр ({time.time()-t0:.1f} с)")
    t0 = time.time()
    blob99 = enc_b(d99, pi99, xor_keys=16)
    assert dec_b(blob99, pi99) == d99
    packed = len(blob99) * math.log2(99) / 8      # цифры base-99 в битах
    print(f"base-99 : архив {len(blob99)} цифр ({time.time()-t0:.1f} с) → "
          f"упаковано {packed:.0f} байт, "
          f"{100*(len(data)-packed)/len(data):+.2f}% от исходных байт")


if __name__ == "__main__":
    scan_D()
    base99_test()
