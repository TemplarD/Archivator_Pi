#!/usr/bin/env python3
"""Честный аудит π-сжатия без предсжатия (--skip-pre).

Считает:
  - валидность найденных stretches (реальная проверка символов)
  - покрытие данных
  - размер архива PIARC v3 (фактический) vs исходный файл
  - π-gain = archive_size - orig_size  (отрицательный = π реально сжимает)
"""
import os, sys, json, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_format import write_piarc_v3
from compression.pi_cpp_accelerator import CPPAccelerator
from hybrid_compress import variable_length_search


def archive_size_with_stretches(orig_len, found, data, min_match_hex):
    """Считает точный размер PIARC v3 архива при данных stretches."""
    blocks = []
    covered = [False] * len(data)
    for (doff, ps, pe, l) in found:
        blocks.append({"start_pos": ps, "end_pos": pe, "length_hex": l,
                       "data_offset": doff})
        bc = l // 2
        for j in range(doff, doff + bc):
            if j < len(covered):
                covered[j] = True
    uncovered = bytes(data[j] for j in range(len(data)) if not covered[j])
    if uncovered:
        blocks.append({"orig_size": len(uncovered), "backup_data": uncovered})
    files = [{"name": "input", "orig_size": orig_len, "xor_key": 0x3F, "blocks": blocks}]
    out = ROOT / "_audit_tmp.piarc"
    write_piarc_v3(str(out), files, flags=0b11, pi_precision=1_000_000)
    sz = os.path.getsize(out)
    out.unlink()
    return sz, len(uncovered)


def main():
    files = ["text_repeated.txt", "low_entropy.bin", "random.bin",
             "long_repeat.bin", "text_utf8.txt"]
    acc = CPPAccelerator(use_cpp=True)
    pi = acc.generate_pi(1_000_000, num_workers=39)
    print(f"π cache: {len(pi)} digits, head={pi[:20]}")

    results = []
    for name in files:
        p = ROOT / "test_compare" / name
        data = p.read_bytes()
        dh = data.hex()
        for mm in (4, 8):
            t0 = time.time()
            found, reducible = variable_length_search(data, pi, min_match_hex=mm)
            invalid = sum(1 for (d, ps, pe, l) in found if dh[d*2:d*2+l] != pi[ps:ps+l])
            sz, uncovered = archive_size_with_stretches(len(data), found, data, mm)
            gain = sz - len(data)
            results.append({
                "file": name, "orig": len(data), "min_match_hex": mm,
                "stretches": len(found), "reducible_bytes": reducible // 2,
                "invalid": invalid, "backup_bytes": uncovered,
                "archive_size": sz, "pi_gain": gain,
                "ratio": round(len(data) / sz, 3) if sz else None,
                "sec": round(time.time() - t0, 2),
            })
            print(f"{name:20s} mm={mm:2d}  stretches={len(found):5d}  "
                  f"reducible={reducible//2:6d}B  invalid={invalid}  "
                  f"archive={sz:6d}B  π-gain={gain:+7d}B  "
                  f"ratio={len(data)/sz:5.2f}x  {time.time()-t0:.2f}s")
    out_path = ROOT / "_audit_results.json"
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2))
    print("saved:", out_path)


if __name__ == "__main__":
    main()
