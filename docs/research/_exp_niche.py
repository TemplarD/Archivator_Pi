#!/usr/bin/env python3
"""Где π реально даёт преимущество, которого нет у brotli/zstd.

Гипотеза: π-словарь выигрывает на данных, которые сами являются фрагментами π
(или π после простой трансформации) — там ссылка стоит O(1) байт на любой объём,
а LZ77/brotli такие данные не жмут вообще (они неотличимы от случайных).

Три случая:
  1) pi_slice.bin    — непрерывный кусок π (4 КБ);
  2) pi_mosaic.bin   — 24 случайных куска π по 512 Б, склеенные (12 КБ);
  3) pi_xor.bin      — кусок π (8 КБ), xor-нутый на 0x5A (как «зашифрованный»).
"""
import bz2
import lzma
import sys
from pathlib import Path

import brotli
import zstandard as zstd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_auto import decompress_any  # noqa: E402
from utils.piarc_auto import compress_best_with_codecs  # noqa: E402

ZC = zstd.ZstdCompressor(level=19)


def main():
    pi_hex = (ROOT / "data/pi_storage/pi_hex_100000000.txt").read_text().strip()
    pi = bytes.fromhex(pi_hex)
    import random
    rnd = random.Random(42)

    cases = {
        "pi_slice.bin": pi[1000:1000 + 4096],
        "pi_xor.bin": bytes(b ^ 0x5A for b in pi[500_000:500_000 + 8192]),
        "pi_mosaic.bin": b"".join(
            pi[rnd.randrange(0, 40_000_000):][:512] for _ in range(24)),
    }
    print(f"{'данные':16s} {'orig':>6s} {'π-архив':>8s} {'кто':>8s} {'%':>7s} "
          f"{'brotli':>7s} {'zstd':>7s} {'lzma':>7s} {'bz2':>7s}  rt")
    for name, data in cases.items():
        blob, info = compress_best_with_codecs(data, pi[:500_000])
        ok = decompress_any(blob, pi[:500_000]) == data
        print(f"{name:16s} {len(data):6d} {len(blob):8d} "
              f"{info.get('wrapper', info.get('fmt')):>8s} "
              f"{100*(len(data)-len(blob))/len(data):+7.2f} "
              f"{len(brotli.compress(data, quality=11)):7d} "
              f"{len(ZC.compress(data)):7d} "
              f"{len(lzma.compress(data, preset=9)):7d} "
              f"{len(bz2.compress(data, 9)):7d}  {ok}"
              f"  [{info.get('const', '')} {info.get('tf', '')}]")


if __name__ == "__main__":
    main()
