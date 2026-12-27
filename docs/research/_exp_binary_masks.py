#!/usr/bin/env python3
"""Почему бинарник не жмётся «масками»: битовые руны, битовые плоскости, маска ненулевых.

Проверяем на куске реального ELF (/usr/bin/python3, 64 КБ) — сравниваем с brotli-11 (22 637 Б).
"""
import math
import sys
from collections import Counter
from pathlib import Path

import brotli
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def entropy(counter, total):
    return -sum(c / total * math.log2(c / total) for c in counter.values())


def main():
    data = Path("/usr/bin/python3").read_bytes()[:65536]
    n = len(data)
    br = len(brotli.compress(data, quality=11))
    bits = np.unpackbits(np.frombuffer(data, dtype=np.uint8))
    nb = len(bits)

    # --- 1. битовые руны (подряд идущие 1 или 0)
    changes = np.flatnonzero(np.diff(bits)) + 1
    run_starts = np.concatenate(([0], changes))
    run_lens = np.diff(np.concatenate((run_starts, [nb])))
    cnt = Counter(run_lens.tolist())
    h_run = entropy(cnt, len(run_lens))
    print(f"бит: {nb:,}; рун (серий одинаковых бит): {len(run_lens):,}; "
          f"средняя длина руна = {run_lens.mean():.2f}")
    print(f"  H(длина руна) = {h_run:.2f} бит → RLE-описание ≈ "
          f"{len(run_lens)*(h_run+1)/8:,.0f} Б (нужен ещё 1 бит на значение руна)")
    print(f"  H(бит) = {entropy(Counter(bits.tolist()), nb):.3f} бит/бит → "
          f"потолок сжатия битового потока {100*entropy(Counter(bits.tolist()), nb)/1:.1f} %")

    # --- 2. битовые плоскости (8 плоскостей, каждая упакована в байты)
    planes = [bits[i::8] for i in range(8)]
    tot = 0
    sizes = []
    for i, pl in enumerate(planes):
        packed = np.packbits(pl).tobytes()
        s = len(brotli.compress(packed, quality=11))
        sizes.append(s)
        tot += s
    print(f"\nбитовые плоскости (8 шт.), brotli каждой: {sizes} → сумма {tot:,} Б "
          f"({100*tot/n:.1f} % файла)")
    print(f"  brotli по файлу целиком: {br:,} Б ({100*br/n:.1f} %)")

    # --- 3. маска «ненулевые байты»
    nz = np.frombuffer(data, dtype=np.uint8)
    mask = (nz != 0).astype(np.uint8)
    mask_packed = np.packbits(mask).tobytes()
    vals = nz[nz != 0].tobytes()
    bm = len(brotli.compress(mask_packed, quality=11))
    bv = len(brotli.compress(vals, quality=11))
    print(f"\nмаска ненулевых: нулей {int((mask==0).sum()):,} из {n:,} "
          f"({100*(mask==0).mean():.1f} %)")
    print(f"  битмап ненулевых: {len(mask_packed):,} Б → brotli {bm:,} Б; "
          f"ненулевые байты: {len(vals):,} Б → brotli {bv:,} Б; сумма {bm+bv:,} Б")

    # --- 4. RLE нулевых байт (padding/выравнивание)
    runs = []
    i = 0
    arr = data
    while i < n:
        if arr[i] == 0:
            j = i
            while j < n and arr[j] == 0:
                j += 1
            if j - i >= 4:
                runs.append((i, j - i))
            i = j
        else:
            i += 1
    zero_bytes = sum(l for _s, l in runs)
    print(f"\nсерии нулевых байт (≥4): {len(runs)} шт., суммарно {zero_bytes:,} Б "
          f"({100*zero_bytes/n:.1f} % файла)")
    print(f"  brotli уже учитывает такие серии → его {br:,} Б и есть практический потолок "
          f"для этого файла")


if __name__ == "__main__":
    main()
