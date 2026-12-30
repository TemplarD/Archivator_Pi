#!/usr/bin/env python3
"""Доказательство: у нас есть ЧИСТЫЙ π-вариант архивации — без brotli/zstd вообще.

Скрипт блокирует импорт brotli и zstandard на уровне builtins, затем сжимает и распаковывает
файлы только нашим форматом (v6d: трансформация + ссылки на π + мини-LZ + range-coder).
"""
import builtins
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

_real_import = builtins.__import__


def _guard(name, *a, **k):
    if name.split(".")[0] in ("brotli", "zstandard"):
        raise ImportError(f"импорт {name} заблокирован (доказательство чистого π-пути)")
    return _real_import(name, *a, **k)


builtins.__import__ = _guard

from utils.piarc_auto import compress_best, decompress_best  # noqa: E402
from utils.piarc_consts import NAMES, get_constant  # noqa: E402

FILES = ["text_utf8.txt", "text_repeated.txt", "long_repeat.bin",
         "low_entropy.bin", "random.bin"]


def main():
    pi_hex = (ROOT / "data/pi_storage/pi_hex_100000000.txt").read_text().strip()
    pi_bytes = bytes.fromhex(pi_hex)[:500_000]
    print(f"{'файл':22s} {'orig':>8s} {'наш π-архив':>12s} {'ratio':>8s}  roundtrip")
    ok_all = True
    for f in FILES:
        data = (ROOT / "test_compare" / f).read_bytes()
        blob, info = compress_best(data, pi_bytes)
        back = decompress_best(blob, pi_bytes)
        ok = back == data
        ok_all &= ok
        print(f"{f:22s} {len(data):8d} {len(blob):12d} {len(blob)/len(data):8.4f}  "
              f"{'OK' if ok else 'FAIL'}  ({info.get('fmt')}, {info.get('const')}, "
              f"{info.get('tf')}, D={info.get('D')}, k={info.get('k')})")
    print("\nблокировка brotli/zstandard активна — значит это чистый π-путь")
    print("ИТОГ:", "все roundtrip OK" if ok_all else "ЕСТЬ ОШИБКИ")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
