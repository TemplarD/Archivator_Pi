#!/usr/bin/env python3
"""Множитель/делитель как трансформация: подгоняем блок под последовательность π.

Идея: трактовать блок как число X и умножать на m (или делить = умножать на обратный по
модулю 2^64). Умножение на НЕЧЁТНОЕ m по модулю 2^64 — биекция, значит трансформация
обратима и стоит log2(256)=8 бит параметра (столько же, сколько у xor/add).

Сравниваем с текущими трансформациями (xor/add по байту): сколько байт удаётся покрыть
ссылками в π и какой ценой.
"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d, v6c_fast as F  # noqa: E402

D = 250_000


def tf_mul(data: bytes, m: int) -> bytes:
    """Умножение блока как числа (big-endian 64-битные слова) на m по модулю 2^64."""
    n = (len(data) // 8) * 8
    if n == 0:
        return data
    a = np.frombuffer(data[:n], dtype=">u8").astype(np.uint64)
    b = (a * np.uint64(m)).astype(">u8").tobytes()
    return b + data[n:]


def tf_div(data: bytes, m: int) -> bytes:
    """Деление = умножение на обратный по модулю 2^64 (m нечётное)."""
    inv = pow(m, -1, 2 ** 64)
    return tf_mul(data, inv)


def score(data: bytes, buf, idx):
    refs = F.find_refs_np(data, buf, idx, D, k=3)
    cov = sum(r[1] for r in refs)
    arch = len(v6d.encode_refs(data, [buf], refs, near=D, tf_kind=0, tf_param=0,
                               const_id=0))
    return len(refs), cov, arch


def main():
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:500_000]
    buf = pi[:D]
    idx = F.build_index(buf, 3)
    for f in ("text_utf8.txt", "long_repeat.bin", "low_entropy.bin"):
        data = (ROOT / "test_compare" / f).read_bytes()
        n, cov, arch = score(data, buf, idx)
        print(f"\n{f}: orig={len(data)}  без трансформации: ссылок={n} покрыто={cov} "
              f"({100*cov/len(data):.1f} %) архив={arch}")

        best_xor = None
        for prm in range(256):
            d = v6c.transform(data, v6c.TF_KINDS["xor"], prm)
            n2, cov2, a2 = score(d, buf, idx)
            if best_xor is None or a2 < best_xor[0]:
                best_xor = (a2, prm, n2, cov2)
        best_add = None
        for prm in range(256):
            d = v6c.transform(data, v6c.TF_KINDS["add"], prm)
            n2, cov2, a2 = score(d, buf, idx)
            if best_add is None or a2 < best_add[0]:
                best_add = (a2, prm, n2, cov2)
        best_mul = None
        for m in range(1, 256, 2):
            for kind, tf in (("mul", tf_mul), ("div", tf_div)):
                d = tf(data, m)
                n2, cov2, a2 = score(d, buf, idx)
                if best_mul is None or a2 < best_mul[0]:
                    best_mul = (a2, f"{kind}={m}", n2, cov2)
        print(f"  лучший xor: архив={best_xor[0]} prm={best_xor[1]} ссылок={best_xor[2]} "
              f"покрыто={best_xor[3]}")
        print(f"  лучший add: архив={best_add[0]} prm={best_add[1]} ссылок={best_add[2]} "
              f"покрыто={best_add[3]}")
        print(f"  лучший mul/div: архив={best_mul[0]} {best_mul[1]} ссылок={best_mul[2]} "
              f"покрыто={best_mul[3]}")


if __name__ == "__main__":
    main()
