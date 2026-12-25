#!/usr/bin/env python3
"""Расчёт: где π-поиск начинает реально сжимать (π-gain < 0).

Модель:
  - π-кэш из D цифр (десятичных).
  - Строка данных в hex; вероятность совпадения L hex-символов ~ D / 16^L.
  - Ссылка на π стоит C = ceil(log2(D)/8) байт (позиция).
  - Stretch длиной b байт (L = 2b hex) экономит b - C байт.

Скрипт:
  1) считает фактический greedy-поиск (все вхождения) для 5 тестовых файлов
     на 1M π и оценивает «идеальный» архив (C = 2.5 Б на ссылку);
  2) моделирует π-gain как функцию D (размера кэша) для этих файлов;
  3) строит график break-even (matplotlib).
"""
import sys, math, json
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from compression.pi_cpp_accelerator import CPPAccelerator

FILES = ["text_repeated.txt", "low_entropy.bin", "random.bin",
         "long_repeat.bin", "text_utf8.txt"]


def build_full_index(pi, k=4):
    idx = defaultdict(list)
    for i in range(len(pi) - k + 1):
        idx[pi[i:i + k]].append(i)
    return idx


def longest_match(dh, pos, pi, positions):
    best = 0
    n = len(dh)
    for p in positions:
        l = 0
        while pos + l < n and p + l < len(pi) and dh[pos + l] == pi[p + l]:
            l += 1
        if l > best:
            best = l
    return best


def greedy_stretches(dh, pi, idx):
    """Greedy longest-match; возвращает список длин в hex-символах (чётные = байты)."""
    out = []
    i = 0
    n = len(dh)
    while i < n - 3:
        positions = idx.get(dh[i:i + 4])
        if positions:
            l = longest_match(dh, i, pi, positions)
            if l >= 4:
                out.append(l)
                i += max(2, (l // 2) * 2)   # шаг по байтам
                continue
        i += 2
    return out


def ref_cost(D):
    """Байт на одну ссылку (позиция в π), округляем вверх."""
    return math.ceil(math.log2(max(D, 2)) / 8)


def best_pi_only(D, lens_hex, N):
    """Оценка «идеального» π-архива для D цифр π.

    Итог: 40 B заголовок + sum(b_i - C) по выгодным ссылкам + непокрытые байты.
    """
    C = ref_cost(D)
    saved = 0
    covered = 0
    for l in lens_hex:
        b = l // 2
        if b > C:
            saved += b - C
            covered += b
    return N - saved, saved, covered, C


def main():
    acc = CPPAccelerator(use_cpp=True)
    pi = acc.generate_pi(1_000_000, num_workers=39)
    idx = build_full_index(pi, 4)

    # ----- 1. Фактические данные на 1M π
    facts = {}
    for name in FILES:
        data = (ROOT / "test_compare" / name).read_bytes()
        dh = data.hex()
        lens = greedy_stretches(dh, pi, idx)
        facts[name] = {"orig": len(data), "lens_hex": lens}
        mx = max(lens) if lens else 0
        print(f"{name:20s} orig={len(data):6d}  "
              f"stretches={len(lens):5d} max_hex={mx:3d}  "
              f"(>=6hex: {sum(1 for l in lens if l >= 6):5d})")

    # ----- 2. Идеальный π-only архив при 1M
    print("\n=== Идеальная кодировка ссылок (C=log2(D)/8 байт) на D=1e6")
    D = 1_000_000
    C = ref_cost(D)
    print(f"  стоимость ссылки: {C} байт  → окупаемость при stretch > {C} байт\n")
    for name, f in facts.items():
        sz, saved, cov, _ = best_pi_only(D, f["lens_hex"], f["orig"])
        print(f"  {name:20s} orig={f['orig']:6d} → архив={sz:6d}  "
              f"({f['orig']/sz:.2f}x)  π-gain={sz-f['orig']:+7d}B")

    # ----- 3. Модель: нужный размер π-кэша для π-gain < 0
    print("\n=== Сколько нужно цифр π, чтобы π-gain стал отрицательным")
    print("  (модель: ссылка C=log2(D)/8 Б; матчи ищем по всей D; "
          "берём только прибыльные stretch)")
    model = {}
    for name, f in facts.items():
        N = f["orig"]
        lens = f["lens_hex"]
        # эмпирическая вероятность встретить stretch данной длины растёт ~ D
        # для D0=1e6 измерено n_l совпадений длины l → экстраполяция n_l * (D/D0)
        base_D = 1_000_000
        rows = []
        for D in [10**6, 3*10**6, 10**7, 3*10**7, 10**8, 3*10**8, 10**9,
                  3*10**9, 10**10, 10**11, 10**12]:
            k = D / base_D
            C = ref_cost(D)
            saved = 0
            for l in lens:
                b = l // 2
                if b > C:
                    saved += (b - C) * k
            sz = N - saved
            rows.append((D, sz, saved, C))
        model[name] = rows
        # первая точка, где sz < N
        be = next((r for r in rows if r[1] < N), None)
        print(f"  {name:20s} break-even: " +
              (f"D ≈ {be[0]:.0e} цифр (C={be[3]}B, архив {be[1]:.0f}B)"
               if be else "не достигается до 1e12"))

    (ROOT / "_breakeven_model.json").write_text(
        json.dumps({"facts": {k: {"orig": v["orig"],
                                  "n": len(v["lens_hex"]),
                                  "max_hex": max(v["lens_hex"]) if v["lens_hex"] else 0}
                              for k, v in facts.items()},
                    "model": {k: rows for k, rows in model.items()}},
                   ensure_ascii=False, indent=1))
    print("\nsaved _breakeven_model.json")

    # ----- 4. График
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(10, 6))
        for name, rows in model.items():
            xs = [r[0] for r in rows]
            ys = [r[1] / facts[name]["orig"] for r in rows]
            ax.plot(xs, ys, marker="o", label=name)
        ax.axhline(1.0, color="red", linestyle="--", label="break-even (архив = исходник)")
        ax.set_xscale("log")
        ax.set_xlabel("Размер π-кэша, цифр (log)")
        ax.set_ylabel("Размер архива / размер исходника")
        ax.set_title("Когда π-поиск начнёт сжимать (π-only, без предсжатия)")
        ax.grid(True, which="both", alpha=0.3)
        ax.legend(fontsize=8)
        out = ROOT / "docs" / "pi_breakeven.png"
        fig.savefig(out, dpi=130, bbox_inches="tight")
        print("plot:", out)
    except Exception as e:
        print("matplotlib недоступен:", e)


if __name__ == "__main__":
    main()
