#!/usr/bin/env python3
"""Модель v2: сколько реально можно выжать из π-ссылок (исправленная математика).

Поправки к первой модели:
  1) Данные в hex (16 символов), а цифры π — десятичные (10 символов).
     Значит совпасть может только hex-строка без букв a-f:
         P_hex(L) = (10/16)^L · (1 − exp(−D / 10^L))
     (в модели v1 стояло 1 − exp(−D/16^L) — это завышение в 1.5–6 раз).
  2) Если искать в ШЕСТНАДЦАТЕРИЧНОМ разложении π (BBP даёт hex-цифры),
     алфавит полный (16 символов) и штрафа нет:
         P_pihex(L) = 1 − exp(−D / 16^L)
  3) Ссылки не перекрываются → число матчей ≤ N/b, а не N.
  4) Стоимость ссылки: C = log2(D)/8 байт (при энтропийном кодировании позиции).

Плюс оценки для fuzzy-матчей (Hamming ≤ 1 бит) и «нескольких словарей».
"""
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def perm(lam):
    return 1.0 - math.exp(-lam)


def saving_hex_decimal(N, D):
    """Поиск data-hex в десятичных цифрах π (текущая реализация проекта)."""
    C = math.log2(D) / 8 if D > 1 else 0
    tot = 0.0
    for b in range(1, 40):
        L = 2 * b
        p = (10 / 16) ** L * perm(D / 10 ** L)
        cnt = (N / b) * p
        if b > C:
            tot += cnt * (b - C)
    return tot


def saving_pihex(N, D):
    """Поиск data-hex в hex-цифрах π (BBP/hex-разложение) — полный алфавит."""
    C = math.log2(D) / 8 if D > 1 else 0
    tot = 0.0
    for b in range(1, 40):
        L = 2 * b
        p = perm(D / 16 ** L)
        cnt = (N / b) * p
        if b > C:
            tot += cnt * (b - C)
    return tot


def saving_fuzzy1(N, D):
    """Fuzzy-1: допускаем 1 отличающийся бит в hex-разложении π.

    Вариантов 8b (по одному биту); цена маски: log2(8b)+1 бит ≈ 0.5 байта.
    """
    C = math.log2(D) / 8 if D > 1 else 0
    tot = 0.0
    for b in range(1, 40):
        L = 2 * b
        var = 8 * b
        p = min(1.0, var * D / 16 ** L)
        cost = C + (math.log2(var) + 1) / 8
        cnt = (N / b) * p
        if b > cost:
            tot += cnt * (b - cost)
    return tot


def best_D(N, fn, lo=18, hi=40):
    best = (0, None, None)
    for e in range(lo, hi):
        for m in (1.0, 1.5, 2.0, 3.0, 5.0):
            D = m * (2 ** e)
            s = fn(N, D)
            if s > best[0]:
                best = (s, D, e)
    return best


def main():
    sizes = {"12 KB": 12000, "100 KB": 102400, "1 MB": 1_048_576}
    print("Максимальная ожидаемая экономия (оптимум по D):\n")
    print(f"{'файл':>10s} | {'hex в decimal π (как сейчас)':>28s} | "
          f"{'hex в hex-π (BBP)':>20s} | {'fuzzy-1':>20s}")
    for name, N in sizes.items():
        a = best_D(N, saving_hex_decimal)
        b = best_D(N, saving_pihex)
        c = best_D(N, saving_fuzzy1)
        print(f"{name:>10s} | {a[0]/N*100:6.3f}%  D≈{a[1]:.0e} | "
              f"{b[0]/N*100:6.3f}%  D≈{b[1]:.0e} | {c[0]/N*100:6.3f}%  D≈{c[1]:.0e}")

    print("\nДетально для 12 KB и разных D (экономия в байтах):")
    print(f"{'D':>10s} | {'hex/dec':>10s} | {'hex/hexπ':>10s} | {'fuzzy1':>10s}")
    for e in (18, 20, 22, 24, 26, 28, 30, 33, 36):
        D = 2 ** e
        print(f"{D:10.0e} | {saving_hex_decimal(12000, D):10.0f} | "
              f"{saving_pihex(12000, D):10.0f} | {saving_fuzzy1(12000, D):10.0f}")

    # вспомогательная таблица: вероятность матча для hex/dec
    print("\nВероятность матча с 1 попытки (D=1e6), hex в decimal π:")
    for L in (4, 5, 6, 7, 8):
        p = (10 / 16) ** L * perm(1e6 / 10 ** L)
        print(f"  L={L} hex ({L/2:.1f} Б): p={p:.4f}")


if __name__ == "__main__":
    main()
