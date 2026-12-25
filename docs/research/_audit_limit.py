#!/usr/bin/env python3
"""Теоретическая модель π-сжатия: границы возможного.

Модель (следует из равномерности цифр π — гипотеза нормальности):
  • π-кэш из D десятичных цифр.
  • Данные в hex (2 hex-символа = 1 байт).
  • Вероятность, что конкретная строка из L hex-символов встретится в π:
        P(L) ≈ 1 − exp(−D / 16^L)
  • Ссылка на позицию в π стоит C = ceil(log2(D)/8) байт.
  • Stretch из b байт (L = 2b) экономит b − C байт.

Из этого: максимальная длина, которую МОЖНО найти в D цифрах:
        16^L ≈ D  →  L ≈ log16(D)  →  b ≈ log2(D)/8 = C
то есть «найденная длина» ≈ «стоимость указателя» — прибыли нет почти всегда.

Скрипт считает ожидаемый размер архива для N байт при разных D и рисует график.
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def ref_cost(D):
    return max(1, math.ceil(math.log2(max(D, 2)) / 8))


def expected_savings(N, D, b_max=64):
    """Ожидаемая экономия байт для N-байтного файла при π-кэше D цифр."""
    C = ref_cost(D)
    total = 0.0
    for b in range(C + 1, b_max + 1):
        L = 2 * b
        lam = D / (16.0 ** L)
        if lam > 1:
            lam = 1.0
        p = 1.0 - math.exp(-lam)
        # ожидаемое число stretch длиной b (позиций N)
        cnt = N * p
        total += cnt * (b - C)
    return total


def main():
    sizes = {"small (12 KB)": 12000, "medium (100 KB)": 102400,
             "large (1 MB)": 1_048_576}
    Ds = [10 ** e for e in range(5, 16)]

    print("=== Теоретический предел π-сжатия (hex-представление) ===")
    print(f"{'D (цифр π)':>14s} {'C,Б':>5s}", end="")
    for name in sizes:
        print(f" {name:>18s}", end="")
    print()
    rows = {}
    for D in Ds:
        C = ref_cost(D)
        print(f"{D:14.0e} {C:5d}", end="")
        for name, N in sizes.items():
            s = expected_savings(N, D)
            ratio = (N - s + 40) / N
            rows.setdefault(name, []).append((D, ratio, s))
            print(f" {ratio:17.4f}x", end="")
        print()

    # максимум, достижимый при любом D
    print("\nЛучший (минимальный) достижимый размер архива при любом D:")
    for name, N in sizes.items():
        best = min(rows[name], key=lambda r: r[1])
        print(f"  {name:18s} N={N:8d}  →  ratio={best[1]:.4f}  "
              f"при D≈{best[0]:.0e} (экономия {best[2]:.0f} B = "
              f"{100*best[2]/N:.2f}%)")

    # график
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(10, 6))
        for name in sizes:
            xs = [r[0] for r in rows[name]]
            ys = [r[1] for r in rows[name]]
            ax.plot(xs, ys, marker="o", label=name)
        ax.axhline(1.0, color="red", linestyle="--", label="1.00 = без сжатия")
        ax.set_xscale("log")
        ax.set_xlabel("Размер π-кэша D, цифр (log scale)")
        ax.set_ylabel("Ожидаемый размер архива / исходный размер")
        ax.set_title("Теоретический предел π-сжатия (цифры π равномерны)")
        ax.grid(alpha=.3)
        ax.legend()
        out = ROOT / "docs" / "pi_theory_limit.png"
        fig.savefig(out, dpi=130, bbox_inches="tight")
        print("\nplot:", out)
    except Exception as e:
        print("matplotlib:", e)


if __name__ == "__main__":
    main()
