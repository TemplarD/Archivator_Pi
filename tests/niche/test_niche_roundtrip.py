#!/usr/bin/env python3
"""Регресс-тесты нишевых данных (там, где π-архиватор сильнее классики).

Запуск: /home/templard/.hermes/hermes-agent/venv/bin/python3 tests/niche/test_niche_roundtrip.py
Проверяем: roundtrip + размер (π-архив должен быть меньше brotli).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d, v6c_fast as F  # noqa: E402
from utils.piarc_consts import NAMES  # noqa: E402
from utils.piarc_auto import decompress_any  # noqa: E402

D = 250_000
PI_CACHE = ROOT / "data" / "pi_storage" / "pi_hex_1000000.txt"


def load_pi() -> bytes:
    if PI_CACHE.exists():
        return bytes.fromhex(PI_CACHE.read_text().strip())[:D]
    raise SystemExit("нет кэша π: data/pi_storage/pi_hex_1000000.txt")


def compress_with(data: bytes, buf: bytes, idx, kind: str, prm: int):
    d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
    refs = F.find_refs_np(d, buf, idx, D, k=3)
    return v6d.encode_refs(d, [buf], refs, near=D, tf_kind=v6c.TF_KINDS[kind],
                           tf_param=prm, const_id=NAMES.index("pi"))


def check(name: str, data: bytes, buf: bytes, idx, cases, brotli_limit: int):
    import brotli
    best = None
    for kind, prm in cases:
        blob = compress_with(data, buf, idx, kind, prm)
        assert decompress_any(blob, buf) == data, f"{name}: roundtrip FAIL"
        if best is None or len(blob) < len(best):
            best = blob
    br = len(brotli.compress(data, quality=11))
    assert len(best) < br, f"{name}: π-архив {len(best)} не меньше brotli {br}"
    assert len(best) < brotli_limit, f"{name}: {len(best)} > лимита {brotli_limit}"
    print(f"  OK {name:22s} orig={len(data):6d}  π={len(best):5d}  brotli={br:6d}  "
          f"выигрыш ×{br/len(best):.1f}")


def main():
    pi = load_pi()
    buf = pi[:D]
    idx = F.build_index(buf, 3)
    print("нишевые регресс-тесты (данные «из π»):")
    # 1. непрерывный срез π
    check("slice", buf[1000:1000 + 4096], buf, idx, [("xor", 0)], 600)
    # 2. срез с xor-«шифром»
    check("slice_xor90", bytes(b ^ 90 for b in buf[5000:5000 + 4096]), buf, idx,
          [("xor", 0), ("xor", 90)], 600)
    # 3. мозаика из кусков π
    import random
    rnd = random.Random(11)
    mosaic = b"".join(buf[rnd.randrange(0, D - 512):][:512] for _ in range(12))
    check("mosaic_12x512", mosaic, buf, idx, [("xor", 0)], 2000)
    print("все нишевые тесты пройдены")


if __name__ == "__main__":
    main()
