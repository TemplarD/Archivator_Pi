#!/usr/bin/env python3
"""Профиль архива PIARC v6c: сколько байт уходит в заголовок, meta, позиции, литералы.

Нужно, чтобы оптимизировать то, что реально занимает место, а не то, что кажется важным.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c  # noqa: E402
from utils.range_coder import RangeDecoder, UIntModel, decode_uint  # noqa: E402

FILES = ["long_repeat.bin", "text_utf8.txt", "text_repeated.txt",
         "low_entropy.bin", "random.bin"]


def profile(blob: bytes):
    assert blob.startswith(v6c.MAGIC), "не v6c"
    p = len(v6c.MAGIC)
    K, p = v6c._rv(blob, p)
    D, p = v6c._rv(blob, p)
    near, p = v6c._rv(blob, p)
    n_refs, p = v6c._rv(blob, p)
    orig_len, p = v6c._rv(blob, p)
    meta_len, p = v6c._rv(blob, p)
    tf_kind, tf_param, const_id = blob[p], blob[p + 1], blob[p + 2]
    p += 3
    header = p
    meta = blob[p:p + meta_len]
    dec = RangeDecoder(meta)
    m_gap, m_len = UIntModel(), UIntModel()
    pairs = []
    for _ in range(n_refs):
        pairs.append((decode_uint(dec, m_gap), decode_uint(dec, m_len)))
    decode_uint(dec, m_gap)
    matched = sum(ln for _g, ln in pairs)
    raw_len = orig_len - matched
    pos_len = len(blob) - header - meta_len - raw_len
    return {
        "total": len(blob), "header": header, "meta": meta_len,
        "positions": pos_len, "literals": raw_len, "n_refs": n_refs,
        "matched": matched, "avg_len": matched / max(n_refs, 1),
        "coverage": matched / max(orig_len, 1),
        "pos_per_ref": 8 * pos_len / max(n_refs, 1),
        "near": near, "D": D, "K": K,
        "tf": f"{tf_kind}/{tf_param}", "orig": orig_len,
    }


def main():
    pi_hex = (ROOT / "data/pi_storage/pi_hex_100000000.txt").read_text().strip()
    from utils.piarc_auto import compress_best
    from utils.piarc_consts import get_constant, NAMES

    pi = bytes.fromhex(pi_hex[:2_000_000])
    # для профиля берём известные лучшие конфиги, чтобы не гонять авто-поиск
    cfgs = {
        "long_repeat.bin": ("2pi", 250_000, 250_000, "add", 45),
        "text_utf8.txt": ("ln2", 250_000, 31_250, "xor", 60),
        "text_repeated.txt": ("pi", 125_000, 15_625, "add", 162),
        "low_entropy.bin": ("sqrt2", 250_000, 250_000, "add", 8),
        "_v6b:random.bin": ("pi", 125_000, 0, None, 64),
    }
    print(f"{'файл':20s} {'orig':>7s} {'архив':>7s} {'hdr':>4s} {'meta':>6s} "
          f"{'позиц':>6s} {'лит':>7s} {'ссылок':>6s} {'ср.дл':>6s} {'покр':>6s} "
          f"{'бит/ссылка':>10s}")
    for f, (cname, D, near, kind, prm) in cfgs.items():
        name = f.replace("_v6b:", "")
        data = (ROOT / "test_compare" / name).read_bytes()
        if f.startswith("_v6b:"):
            from utils import piarc_v6b as v6b
            blob = v6b.encode(data, pi[:D], xor_keys=prm)
            print(f"{name:20s} {len(data):7d} {len(blob):7d}   —      —      — "
                  f"{'—':>7s} {'—':>6s} {'—':>6s} {'—':>6s} {'—':>10s}  (v6b)")
            continue
        buf = pi[:D] if cname == "pi" else get_constant(cname, D)[:D]
        idx = v6c.index3(buf)
        d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
        refs = v6c.find_refs(d, [buf], [idx], near=near)
        blob = v6c.encode_refs(d, [buf], refs, near=near,
                               tf_kind=v6c.TF_KINDS[kind], tf_param=prm,
                               const_id=NAMES.index(cname))
        pr = profile(blob)
        print(f"{name:20s} {len(data):7d} {pr['total']:7d} {pr['header']:4d} "
              f"{pr['meta']:6d} {pr['positions']:6d} {pr['literals']:7d} "
              f"{pr['n_refs']:6d} {pr['avg_len']:6.2f} {pr['coverage']:6.1%} "
              f"{pr['pos_per_ref']:10.2f}")


if __name__ == "__main__":
    main()
