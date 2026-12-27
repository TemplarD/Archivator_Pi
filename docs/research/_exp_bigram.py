#!/usr/bin/env python3
"""2-байтные матчи: с дедупликацией ссылка подешевела, и биграмма может окупиться.

P(биграмма есть в π из D=125k байт) = 1-exp(-125000/65536) ≈ 85 %.
Если ссылка стоит ~11–12 бит (индекс в таблице + gap/len), то 2 байта (16 бит)
окупаются. Проверяем: индекс по 2-граммам, жадный отбор, кодирование в v6d.
"""
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d  # noqa: E402
from utils.piarc_consts import NAMES, get_constant  # noqa: E402

CFG = {
    "text_utf8.txt": ("ln2", 125_000, 15_625, "add", 43),
    "text_repeated.txt": ("pi", 125_000, 15_625, "add", 162),
    "low_entropy.bin": ("sqrt2", 250_000, 250_000, "xor", 16),
    "long_repeat.bin": ("2pi", 250_000, 250_000, "add", 45),
}


def codes2(buf: bytes) -> np.ndarray:
    a = np.frombuffer(buf, dtype=np.uint8).astype(np.uint32)
    return (a[:-1] << 8) | a[1:]


def build2(buf: bytes):
    c = codes2(buf)
    order = np.argsort(c, kind="stable")
    return c[order], order.astype(np.int64)


def refs_min2(data: bytes, buf: bytes, idx2, near: int, ref_cost: float,
              max_cands: int = 8, max_match: int = 64):
    sc, sp = idx2
    n, D = len(data), len(buf)
    dc = codes2(data)
    left = np.searchsorted(sc, dc, "left")
    right = np.searchsorted(sc, dc, "right")
    refs = []
    i = 0
    while i + 2 <= n:
        a, b = int(left[i]), int(right[i])
        if b <= a:
            i += 1
            continue
        best_l, best_p = 0, -1
        for p in sp[a:min(b, a + max_cands)]:
            p = int(p)
            l = 2
            while i + l < n and p + l < D and data[i + l] == buf[p + l] \
                    and l < max_match:
                l += 1
            if l > best_l:
                best_l, best_p = l, p
        if best_l >= 2 and 8 * best_l > ref_cost + 4:
            refs.append((i, best_l, 0, best_p))
            i += best_l
        else:
            i += 1
    return refs


def main():
    pi = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                       .read_text().strip())[:500_000]
    print(f"{'файл':20s} {'ref_cost':>9s} {'ссылок':>7s} {'покр':>7s} {'uniq':>6s} "
          f"{'архив':>7s} {'%':>7s} {'rt':>5s}")
    for f, (cname, D, near, kind, prm) in CFG.items():
        data = (ROOT / "test_compare" / f).read_bytes()
        buf = pi[:D] if cname == "pi" else get_constant(cname, D)[:D]
        idx2 = build2(buf)
        d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
        for c in (8, 11, 14, 17):
            refs = refs_min2(d, buf, idx2, near, c)
            blob = v6d.encode_refs(d, [buf], refs, near=near,
                                   tf_kind=v6c.TF_KINDS[kind], tf_param=prm,
                                   const_id=NAMES.index(cname))
            ok = v6d.decode(blob, [buf]) == data
            h = v6d.peek_header(blob)
            cov = sum(r[1] for r in refs)
            print(f"{f:20s} {c:9d} {len(refs):7d} {cov/len(data):7.1%} "
                  f"{h['n_uniq']:6d} {len(blob):7d} "
                  f"{100*(len(data)-len(blob))/len(data):+7.2f} {str(ok):>5s}")
        print()


if __name__ == "__main__":
    main()
