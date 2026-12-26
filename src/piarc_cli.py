#!/usr/bin/env python3
"""CLI архиватора PIARC v6 (π-сжатие с энтропийным обрамлением).

    python3 -m src.piarc_cli compress <file> [-o file.piarc] [--pi-len N]
    python3 -m src.piarc_cli decompress <file.piarc> -o <file>
    python3 -m src.piarc_cli info <file.piarc>
    python3 -m src.piarc_cli gpu

π-словарь: data/pi_storage/pi_hex_<N>.txt (если нет — генерируется через gmpy2).
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_v6 import encode, decode, MAGIC  # noqa: E402

PI_DIR = ROOT / "data" / "pi_storage"


def pi_hex_path(n: int) -> Path:
    return PI_DIR / f"pi_hex_{n}.txt"


def ensure_pi_hex(n: int) -> str:
    """Возвращает n hex-цифр π (из кэша или генерирует через gmpy2)."""
    p = pi_hex_path(n)
    if p.exists():
        s = p.read_text().strip()
        if len(s) >= n:
            return s[:n]
    if n <= 1_000_000 and pi_hex_path(1_000_000).exists():
        return pi_hex_path(1_000_000).read_text().strip()[:n]
    try:
        import gmpy2
        from gmpy2 import const_pi, floor, mpz
        gmpy2.get_context().precision = 4 * n + 256
        s = mpz(floor((const_pi() - 3) * mpz(16) ** n)).digits(16).rjust(n, "0")
    except Exception as exc:  # pragma: no cover
        raise SystemExit(f"не удалось получить π: {exc}")
    PI_DIR.mkdir(parents=True, exist_ok=True)
    p.write_text(s)
    return s


def cmd_compress(a):
    data = Path(a.file).read_bytes()
    pi = ensure_pi_hex(a.pi_len)
    blob = encode(data, pi, min_bytes=a.min_bytes)
    out = Path(a.output) if a.output else Path(a.file + ".piarc")
    out.write_bytes(blob)
    ratio = len(blob) / len(data) if data else 0
    print(f"{a.file} → {out}")
    print(f"  orig={len(data)}  архив={len(blob)}  π-gain={len(blob)-len(data):+d}  "
          f"ratio={ratio:.4f}  (π: {a.pi_len} hex-цифр)")


def cmd_decompress(a):
    blob = Path(a.file).read_bytes()
    if not blob.startswith(MAGIC):
        raise SystemExit("не PIARC v6 архив")
    # D читаем из заголовка
    pos = len(MAGIC)
    D, pos = _varint(blob, pos)
    pi = ensure_pi_hex(D)
    data = decode(blob, pi)
    out = Path(a.output) if a.output else Path(a.file[:-6] if a.file.endswith(".piarc") else a.file + ".out")
    out.write_bytes(data)
    print(f"{a.file} → {out}  ({len(data)} байт)")


def cmd_info(a):
    blob = Path(a.file).read_bytes()
    if not blob.startswith(MAGIC):
        raise SystemExit("не PIARC v6 архив")
    p = len(MAGIC)
    vals = []
    for _ in range(5):
        v, p = _varint(blob, p)
        vals.append(v)
    D, n_refs, orig_len, meta_len, pbits = vals
    stored = orig_len - n_refs  # информативно
    print(f"PIARC v6: D={D:,} hex-цифр π, ссылок={n_refs:,}, orig={orig_len:,}, "
          f"meta={meta_len:,} Б, pbits={pbits}, файл={len(blob):,} Б")
    print(f"  цена ссылки ≈ {pbits/8:.2f} Б (позиция) + {meta_len/max(n_refs,1):.2f} Б (обрамление)")
    print(f"  π-gain = {len(blob)-orig_len:+d} Б ({100*(len(blob)-orig_len)/max(orig_len,1):+.2f} %)")


def cmd_gpu(a):
    from gpu_backend import gpu_info
    print(gpu_info())


def _varint(data, pos):
    v = 0
    shift = 0
    while True:
        b = data[pos]
        pos += 1
        v |= (b & 0x7F) << shift
        if not (b & 0x80):
            return v, pos
        shift += 7


def main(argv=None):
    ap = argparse.ArgumentParser(prog="piarc", description="PIARC v6 — π-архиватор")
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("compress", help="сжать файл")
    c.add_argument("file")
    c.add_argument("-o", "--output")
    c.add_argument("--pi-len", type=int, default=1_000_000,
                   help="сколько hex-цифр π использовать (default 1e6)")
    c.add_argument("--min-bytes", type=int, default=3,
                   help="минимальная длина ссылки в байтах (default 3)")
    c.set_defaults(func=cmd_compress)

    d = sub.add_parser("decompress", help="распаковать")
    d.add_argument("file")
    d.add_argument("-o", "--output")
    d.set_defaults(func=cmd_decompress)

    i = sub.add_parser("info", help="показать заголовок архива")
    i.add_argument("file")
    i.set_defaults(func=cmd_info)

    g = sub.add_parser("gpu", help="показать GPU-устройства и профиль")
    g.set_defaults(func=cmd_gpu)

    args = ap.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
