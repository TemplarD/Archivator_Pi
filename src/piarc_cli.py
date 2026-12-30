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
from utils.piarc_v6b import (encode as encode_b, decode as decode_b,  # noqa: E402
                             MAGIC as MAGIC_B)
from utils.piarc_v6c import MAGIC as MAGIC_C  # noqa: E402
from utils.piarc_v6d import MAGIC as MAGIC_D  # noqa: E402
from utils.piarc_v6b_auto import auto_encode  # noqa: E402
from utils.piarc_auto import (compress_best, decompress_best,  # noqa: E402
                               compress_best_with_codecs, decompress_any,
                               MAGIC_X)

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
    want_hex = max(a.pi_len, 2_000_000, 2 * getattr(a, "deep", 0))
    if not getattr(a, "deep", 0):
        big = PI_DIR / "pi_hex_100000000.txt"
        want_hex = max(want_hex, 100_000_000 if big.exists() else 8_000_000)
    pi_hex = ensure_pi_hex(want_hex)
    out = Path(a.output) if a.output else Path(a.file + ".piarc")
    if a.mode == "hex":
        pi = pi_hex[:a.pi_len]
        blob = encode(data, pi, min_bytes=a.min_bytes)
        info = {"mode": "v6-hex", "D_bytes": len(pi) // 2, "xor_keys": 0}
    else:
        pi_bytes = bytes.fromhex(pi_hex)
        if getattr(a, "win_to", 0):
            # окно словаря: индекс строится только по pi[from:to], позиции — абсолютные
            from utils import piarc_v6c as _c, piarc_v6d as _d, v6c_fast as _f
            frm, to = int(a.win_from), int(a.win_to)
            full = pi_bytes[:to]
            win = full[frm:to]
            best = None
            for k in (2, 3):
                idx_w = _f.build_index(win, k)
                for kind in ("xor", "add"):
                    for prm in range(256):
                        dd = _c.transform(data, _c.TF_KINDS[kind], prm)
                        refs = _f.find_refs_np(dd, win, idx_w, len(win),
                                               ref_cost=11.0 if k == 2 else None,
                                               k=k, max_cands=4 if k == 2 else 24)
                        refs = [(o, l, did, p + frm) for (o, l, did, p) in refs]
                        blob = _d.encode_refs(dd, [full], refs, near=len(full),
                                              tf_kind=_c.TF_KINDS[kind], tf_param=prm,
                                              const_id=0)
                        if best is None or len(blob) < len(best[0]):
                            best = (blob, {"fmt": "v6d", "const": "pi", "D": to,
                                           "near": to, "tf": f"{kind}={prm}",
                                           "window": [frm, to], "k": k})
            blob, info = best
        elif getattr(a, "deep", 0):
            from utils.piarc_parallel import compress_best as _par
            deep = int(a.deep)
            blob, info = _par(data, pi_bytes[:deep],
                              d_opts=(125_000, 250_000, deep), names=("pi",))
        else:
            # прунер по умолчанию для больших файлов (> 50 КБ): он и быстрее, и точнее
            # (Консилиум №29: low_entropy 1 246 → 970 Б и ×3 по времени)
            pk = int(getattr(a, "prune_k", 0))
            if pk == 0 and len(data) > 50_000:
                pk = 8
            if getattr(a, "best", False):
                # отдельный режим «выбрать лучший»: наш π-формат vs brotli-11 vs zstd-19
                blob, info = compress_best_with_codecs(data, pi_bytes,
                                                       fast=len(data) > 50_000,
                                                       prune_k=pk)
            else:
                # основной путь — только наш π-формат (v6d), без классических кодеков
                blob, info = compress_best(data, pi_bytes,
                                           fast=len(data) > 50_000,
                                           prune_k=pk)
            # если классика победила — пробуем глубокий π-словарь (ниша «данные из π»).
            # По умолчанию ВЫКЛЮЧЕНО: на 100-КБ файле это 5+ минут и без вывода (Консилиум №31);
            # включается флагом --auto-deep или явным --deep N.
            auto_deep = (4_000_000, 50_000_000) if getattr(a, "auto_deep", False) else ()
            for deep_auto in auto_deep:
                if len(pi_bytes) < deep_auto:
                    continue
                try:
                    from utils.piarc_parallel import compress_best as _par
                    b2, i2 = _par(data, pi_bytes[:deep_auto],
                                  d_opts=(250_000, deep_auto), names=("pi",))
                    if len(b2) < len(blob):
                        blob, info = b2, i2
                        break          # ниша найдена — глубже не нужно
                except Exception:                        # noqa: BLE001
                    pass
        info["mode"] = info["fmt"]
        # --- дообучение: записываем пример (данные → лучший конфиг) в датасет
        try:
            tf = str(info.get("tf", ""))
            if "=" not in tf and getattr(a, "collect", False):
                tf = str((info.get("pi_info") or {}).get("tf", ""))
            if "=" in tf:
                kind, prm = tf.split("=", 1)
                from ml.guide import add_sample
                add_sample(data, kind, int(prm))
        except Exception:                        # noqa: BLE001
            pass
    out.write_bytes(blob)
    ratio = len(blob) / len(data) if data else 0
    print(f"{a.file} → {out}")
    print(f"  orig={len(data)}  архив={len(blob)}  π-gain={len(blob)-len(data):+d}  "
          f"ratio={ratio:.4f}")
    print(f"  режим={info['mode']}  " +
          "  ".join(f"{k}={v}" for k, v in info.items()
                   if k not in ("fmt", "mode", "candidates")))
    if info.get("candidates"):
        tbl = "  ".join(f"{k}={v} Б" for k, v in info["candidates"].items())
        print(f"  сравнение вариантов: {tbl}  → взят {info.get('wrapper', info['mode'])}")


def cmd_decompress(a):
    blob = Path(a.file).read_bytes()
    out = Path(a.output) if a.output else Path(
        a.file[:-6] if a.file.endswith(".piarc") else a.file + ".out")
    if blob.startswith(MAGIC_X):
        data = decompress_any(blob)
        out.write_bytes(data)
        print(f"{a.file} → {out}  ({len(data)} байт, обёртка PIARX)")
        return
    if blob.startswith(MAGIC_D) or blob.startswith(MAGIC_C):
        from utils.piarc_consts import NAMES
        if blob.startswith(MAGIC_D):
            from utils.piarc_v6d import peek_header
        else:
            from utils.piarc_v6c import peek_header
        h = peek_header(blob)
        pi = None
        if h["const_id"] == 0:
            pi = bytes.fromhex(ensure_pi_hex(2 * h["D"])[:2 * h["D"]])
        data = decompress_best(blob, pi)
    elif blob.startswith(MAGIC_B):
        pos = len(MAGIC_B)
        D, pos = _varint(blob, pos)
        pi = bytes.fromhex(ensure_pi_hex(2 * D)[:2 * D])
        data = decode_b(blob, pi)
    elif blob.startswith(MAGIC_C):
        from utils.piarc_v6c import peek_header
        from utils.piarc_consts import NAMES
        h = peek_header(blob)
        pi = None
        if h["const_id"] == 0:
            pi = bytes.fromhex(ensure_pi_hex(2 * h["D"])[:2 * h["D"]])
        data = decompress_best(blob, pi)
    elif blob.startswith(MAGIC):
        pos = len(MAGIC)
        D, pos = _varint(blob, pos)
        data = decode(blob, ensure_pi_hex(D))
    else:
        raise SystemExit("не PIARC v6/v6b архив")
    out.write_bytes(data)
    print(f"{a.file} → {out}  ({len(data)} байт)")


def cmd_info(a):
    blob = Path(a.file).read_bytes()
    if blob.startswith(MAGIC_C):
        from utils.piarc_v6c import TF_KINDS
        rev = {v: k for k, v in TF_KINDS.items()}
        p = len(MAGIC_C)
        K, p = _varint(blob, p)
        D, p = _varint(blob, p)
        near, p = _varint(blob, p)
        n_refs, p = _varint(blob, p)
        orig_len, p = _varint(blob, p)
        meta_len, p = _varint(blob, p)
        tf_kind, tf_param = blob[p], blob[p + 1]
        print(f"PIARC v6c: K={K} словарей по {D:,} Б, near={near:,}, ссылок={n_refs:,}, "
              f"orig={orig_len:,}, meta={meta_len:,} Б, "
              f"tf={rev.get(tf_kind, tf_kind)}={tf_param}, файл={len(blob):,} Б")
        print(f"  π-gain = {len(blob)-orig_len:+d} Б "
              f"({100*(len(blob)-orig_len)/max(orig_len,1):+.2f} %)")
        return
    if blob.startswith(MAGIC_D):
        from utils.piarc_v6d import peek_header
        from utils.piarc_consts import NAMES
        h = peek_header(blob)
        cname = NAMES[h["const_id"]] if h["const_id"] < len(NAMES) else "?"
        print(f"PIARC v6d: const={cname} D={h['D']:,} Б, near={h['near']:,}, "
              f"ссылок={h['n_refs']:,}, orig={h['orig_len']:,}, "
              f"tf={h['tf_kind']}/{h['tf_param']}, "
              f"dedup={h['dedup']} uniq={h['n_uniq']}, файл={len(blob):,} Б")
        print(f"  π-gain = {len(blob)-h['orig_len']:+d} Б "
              f"({100*(len(blob)-h['orig_len'])/max(h['orig_len'],1):+.2f} %)")
        return
    if blob.startswith(MAGIC_B):
        p = len(MAGIC_B)
        vals = []
        for _ in range(5):
            v, p = _varint(blob, p)
            vals.append(v)
        D, n_refs, orig_len, meta_len, pbits = vals
        xor_key = blob[p]
        print(f"PIARC v6b: D={D:,} байт π, ссылок={n_refs:,}, orig={orig_len:,}, "
              f"meta={meta_len:,} Б, pbits={pbits}, xor_key={xor_key}, "
              f"файл={len(blob):,} Б")
        print(f"  цена ссылки ≈ {pbits/8:.2f} Б (позиция) + "
              f"{meta_len/max(n_refs,1):.2f} Б (обрамление)")
        print(f"  π-gain = {len(blob)-orig_len:+d} Б "
              f"({100*(len(blob)-orig_len)/max(orig_len,1):+.2f} %)")
        return
    if not blob.startswith(MAGIC):
        raise SystemExit("не PIARC v6/v6b архив")
    p = len(MAGIC)
    vals = []
    for _ in range(5):
        v, p = _varint(blob, p)
        vals.append(v)
    D, n_refs, orig_len, meta_len, pbits = vals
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
    c.add_argument("--mode", choices=("auto", "hex"), default="auto",
                   help="auto = байтовый словарь v6b + подбор D и XOR-ключа; hex = v6")
    c.add_argument("--xor-keys", type=int, default=64,
                   help="сколько XOR-ключей перебрать (v6b)")
    c.add_argument("--deep", type=int, default=0,
                   help="глубина π-словаря в байтах (например 4000000) — для данных «из π»")
    c.add_argument("--auto-deep", dest="auto_deep", action="store_true",
                   help="разрешить автоматический глубокий скан (D=4M/50M) — медленно, минуты")
    c.add_argument("--best", dest="best", action="store_true",
                   help="сравнить наш π-формат с brotli-11 и zstd-19 и взять лучший (обёртка PIARX);"
                        " по умолчанию используется только наш π-формат")
    c.add_argument("--from", dest="win_from", type=int, default=0,
                   help="начало окна словаря (байты π)")
    c.add_argument("--to", dest="win_to", type=int, default=0,
                   help="конец окна словаря; вместе с --from ищет только внутри окна")
    c.add_argument("--prune", dest="prune_k", type=int, default=0,
                   help="сузить перебор до top-K конфигов нейросети-проводника (0 = выкл.)")
    c.add_argument("--collect", dest="collect", action="store_true",
                   help="писать пример (данные→лучший конфиг) в датасет даже если π проиграл")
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
