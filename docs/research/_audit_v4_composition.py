#!/usr/bin/env python3
"""Разбор состава v4-архива: нет ли лишних данных (дублей, «тестовой» инфы).

Считает:
  • сколько байт данных реально восстановлено из π (PI-ссылки),
  • сколько байт ушло в RAW (не нашлось в π),
  • сколько байт занимают сами теги/varint'ы,
  • есть ли перекрытия/дубли (RAW поверх PI).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from compression.pi_cpp_accelerator import CPPAccelerator
from utils.piarc_v4 import build_index, encode_pi_file, pi_stretches, _wvar

FILES = ["text_repeated.txt", "low_entropy.bin", "random.bin",
         "long_repeat.bin", "text_utf8.txt"]


def main():
    acc = CPPAccelerator(use_cpp=True)
    pi = acc.generate_pi(1_000_000, num_workers=39)
    idx = build_index(pi, 4)

    print(f"{'file':20s} {'orig':>7s} {'PI_b':>7s} {'RAW_b':>7s} "
          f"{'PI_ops':>7s} {'RAW_ops':>8s} {'ovh_B':>7s} {'sum':>8s} "
          f"{'dups':>5s}")
    for name in FILES:
        data = (ROOT / "test_compare" / name).read_bytes()
        ops = encode_pi_file(data, pi, idx=idx, min_match_hex=4)

        pi_b = pi_ops = raw_b = raw_ops = 0
        covered_mask = [False] * len(data)
        pos = 0
        dups = 0
        for op in ops:
            if op[0] == "RAW":
                raw_b += len(op[1]); raw_ops += 1
                for j in range(pos, pos + len(op[1])):
                    if covered_mask[j]:
                        dups += 1
                    covered_mask[j] = True
                pos += len(op[1])
            else:
                _, ppos, nb = op
                pi_ops += 1; pi_b += nb
                for j in range(pos, pos + nb):
                    if covered_mask[j]:
                        dups += 1
                    covered_mask[j] = True
                pos += nb

        ovh = sum((1 + len(_wvar(len(op[1]))) if op[0] == "RAW"
                   else 1 + len(_wvar((op[1] << 4) | (op[2] - 1)))) for op in ops)
        total = 12 + 12 + 26  # header (6 magic + 2 + 8 + 4 + name/len/ops)
        print(f"{name:20s} {len(data):7d} {pi_b:7d} {raw_b:7d} "
              f"{pi_ops:7d} {raw_ops:8d} {ovh:7d} {pi_b+raw_b+ovh:8d} {dups:5d}")

    # сколько стоит одна ссылка в среднем и что даёт упаковка RAW в один блок
    print("\nПроверка: RAW одним блоком (без тега на каждый разрыв):")
    for name in FILES[:5]:
        data = (ROOT / "test_compare" / name).read_bytes()
        ops = encode_pi_file(data, pi, idx=idx, min_match_hex=4)
        raw = b"".join(op[1] for op in ops if op[0] == "RAW")
        pis = [op for op in ops if op[0] == "PI"]
        gaps = [op for op in ops if op[0] == "RAW"]
        cur = sum((1 + len(_wvar(len(op[1]))) if op[0] == "RAW"
                   else 1 + len(_wvar((op[1] << 4) | (op[2] - 1)))) for op in ops)
        compact = (1 + len(_wvar(len(raw))) + len(raw)     # один RAW-блок
                   + sum(1 + len(_wvar((op[1] << 4) | (op[2] - 1))) for op in pis))
        print(f"  {name:20s} текущий={cur:6d}  RAW-одним-блоком={compact:6d} "
              f"(-{cur-compact})")


if __name__ == "__main__":
    main()
