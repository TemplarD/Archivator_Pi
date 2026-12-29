#!/usr/bin/env python3
"""Регресс-тест трансформации mul (умножение big-endian u64 на нечётное m mod 2^64).

Проверяем: обратимость на длинах, кратных и не кратных 8 (хвост не должен меняться),
сквозной roundtrip через v6d на нишевых данных и что чётное m отвергается.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d, v6c_fast as F  # noqa: E402
from utils.piarc_auto import decompress_any  # noqa: E402

MUL = v6c.TF_KINDS["mul"]
D = 250_000


def main():
    # 1) обратимость на разных длинах и m (включая хвосты 1..7 байт)
    for ln in (1, 5, 7, 8, 9, 13, 16, 31, 64):
        data = bytes((i * 37 + 11) & 0xFF for i in range(ln))
        for m in (1, 3, 5, 75, 147, 255):
            t = v6c.transform(data, MUL, m)
            assert len(t) == len(data), f"длина изменилась: {ln}/{m}"
            assert t[ln - (ln % 8):] == data[ln - (ln % 8):], f"хвост изменён: {ln}/{m}"
            assert v6c.inverse_transform(t, MUL, m) == data, f"не обратимо: {ln}/{m}"
    print("  OK обратимость mul (9 длин × 6 m, хвосты не тронуты)")

    # 2) чётное m должно отвергаться
    try:
        v6c.inverse_transform(b"\x00" * 8, MUL, 4)
        raise AssertionError("чётное m принято, а не должно")
    except ValueError:
        print("  OK чётное m отвергается")

    # 3) сквозной roundtrip через v6d: данные = π-срез, пропущенный через ОБРАТНОЕ mul,
    #    поэтому после transform(mul, 75) они снова совпадают с π и жмутся ссылками
    cache = ROOT / "data" / "pi_storage" / "pi_hex_1000000.txt"
    pi = bytes.fromhex(cache.read_text().strip())[:D]
    idx = F.build_index(pi, 3)
    slice_pi = pi[1000:1000 + 4096]
    data = v6c.inverse_transform(slice_pi, MUL, 75)
    d = v6c.transform(data, MUL, 75)
    assert d == slice_pi, "transform(inverse(x)) != x"
    refs = F.find_refs_np(d, pi, idx, D, k=3)
    blob = v6d.encode_refs(d, [pi], refs, near=D, tf_kind=MUL, tf_param=75, const_id=0)
    back = decompress_any(blob, pi)
    assert back == data, "roundtrip failed"
    import brotli
    br = len(brotli.compress(data, quality=11))
    print(f"  OK roundtrip mul: orig={len(data)} архив={len(blob)} brotli={br}")
    assert len(blob) < br, "π-архив не меньше brotli"


if __name__ == "__main__":
    main()
