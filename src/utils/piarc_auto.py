"""Авто-выбор лучшего кодировщика: v6b (байты+XOR) и v6c (константы × трансформации × тиры).

Поиск в 4 стадии; кандидаты ищутся numpy-индексом (v6c_fast) — это ~10× быстрее
python-dict, поэтому перебор покрывает больше комбинаций:
  1) все константы × xor/add × тиры (шаг 8);
  2) топ-2 константы + π × (xor|add) × оба D × оба тира (шаг 4);
  3) доводка шагом 1 по каждому top × 2D × 2near × 2kind;
  4) полный скан параметра 0..255 для лучшего конфига.
Плюс baseline v6b (байтовый словарь π + перебор XOR-ключей).
"""
from __future__ import annotations

from . import piarc_v6b as v6b
from . import piarc_v6c as v6c
from . import piarc_v6d as v6d
try:
    from . import v6c_fast as fastidx
except Exception:                      # numpy недоступен — fallback на dict-поиск
    fastidx = None
from .piarc_consts import NAMES, available, get_constant

MAGIC_B = v6b.MAGIC
MAGIC_C = v6c.MAGIC
D_OPTS = (125_000, 250_000)


def compress_best(data: bytes, pi_bytes: bytes, fast: bool = False,
                  parallel: bool | None = None, prune_k: int = 0):
    # Большие файлы (> 50 КБ) сразу отправляем в параллельный скан: стадийный поиск ниже
    # на 100-КБ файле занимает минуты (Консилиум №31), а параллельный с --prune 8 — 39 с.
    if len(data) > 50_000:
        try:
            from .piarc_parallel import compress_best as _par_best
            return _par_best(data, pi_bytes, prune_k=prune_k)
        except Exception:                        # noqa: BLE001
            pass
    """Лучший архив: по умолчанию — параллельный полный скан (v6d + биграммы)."""
    if parallel is None:
        import os
        parallel = (not fast) and (os.cpu_count() or 1) >= 4
    if parallel:
        try:
            from .piarc_parallel import compress_best as _par_best
            return _par_best(data, pi_bytes, prune_k=prune_k)
        except Exception:                    # noqa: BLE001 — падаем в послед. путь
            pass
    best = None

    # --- baseline: v6b (байтовый словарь π + XOR-ключи)
    for D in (125_000, 250_000, 500_000):
        if D > len(pi_bytes):
            continue
        for keys in ((1, 16) if fast else (1, 16, 64)):
            blob = v6b.encode(data, pi_bytes[:D], xor_keys=keys)
            if best is None or len(blob) < len(best[0]):
                best = (blob, {"fmt": "v6b", "const": "pi", "D": D,
                               "xor_keys": keys})

    cache: dict[tuple[int, int, int], tuple[bytes, tuple]] = {}

    def get(name: str, ci: int, D: int, k: int = 3):
        key = (ci, D, k)
        if key not in cache:
            buf = pi_bytes[:D] if (name == "pi" and len(pi_bytes) >= D) \
                else get_constant(name, D)
            buf = buf[:D]
            idx = fastidx.build_index(buf, k) if fastidx else v6c.index3(buf)
            cache[key] = (buf, idx)
        return cache[key]

    def cand(ci: int, name: str, D: int, near: int, kind: str, prm: int):
        buf, _idx3 = get(name, ci, D, 3)
        if len(buf) < D:
            return None
        d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
        best_blob, best_fmt = None, "v6c"
        for k, rcost, mc in ((3, None, 24), (2, 11.0, 4)):
            if fastidx:
                refs = fastidx.find_refs_np(d, buf, get(name, ci, D, k)[1], near,
                                            ref_cost=rcost, k=k, max_cands=mc)
            else:
                refs = v6c.find_refs(d, [buf], [get(name, ci, D, k)[1]], near=near)
            for blob, fmt in (
                    (v6c.encode_refs(d, [buf], refs, near=near,
                                     tf_kind=v6c.TF_KINDS[kind], tf_param=prm,
                                     const_id=ci), "v6c"),
                    (v6d.encode_refs(d, [buf], refs, near=near,
                                     tf_kind=v6c.TF_KINDS[kind], tf_param=prm,
                                     const_id=ci), "v6d")):
                if best_blob is None or len(blob) < len(best_blob):
                    best_blob, best_fmt = blob, fmt
        return best_blob, {"fmt": best_fmt, "const": name, "D": D, "near": near,
                           "tf": f"{kind}={prm}"}

    names = available()
    step1 = 16 if fast else 8

    # --- стадия 1: все константы × xor|add × тиры
    cands = []
    for ci, name in enumerate(names):
        for D in (125_000,):
            for near in (D, D // 8):
                for kind in ("xor", "add"):
                    for prm in range(0, 64, step1):
                        r = cand(ci, name, D, near, kind, prm)
                        if r is None:
                            continue
                        cands.append((len(r[0]), ci, name, near))
                        if len(r[0]) < len(best[0]):
                            best = r
    cands.sort(key=lambda x: x[0])

    top, seen = [], set()
    for size, ci, name, near in cands:
        if name in seen:
            continue
        seen.add(name)
        top.append((ci, name))
        if len(top) == 2:
            break
    if 0 not in seen:                 # π участвует всегда
        top.append((0, "pi"))

    # --- стадия 2
    st2 = []
    step2 = 8 if fast else 4
    for ci, name in top:
        for D in D_OPTS:
            for near in (D, D // 8):
                for kind in ("xor", "add"):
                    for prm in range(0, 64, step2):
                        r = cand(ci, name, D, near, kind, prm)
                        if r is None:
                            continue
                        st2.append((len(r[0]), ci, name, D, near, kind))
                        if len(r[0]) < len(best[0]):
                            best = r
    st2.sort(key=lambda x: x[0])

    # --- стадии 3–4: полный скан параметра 0..255 по всем top-константам,
    #     обоим D, обоим тирам, xor|add (bytes.translate делает скан быстрым)
    if not fast:
        for ci, name in top:
            for D in D_OPTS:
                for near in (D, D // 8):
                    for kind in ("xor", "add"):
                        for prm in range(0, 256):
                            r = cand(ci, name, D, near, kind, prm)
                            if r is not None and len(r[0]) < len(best[0]):
                                best = r
    return best


MAGIC_X = b"PIARX\x00"          # обёртка: 1 байт кодека + payload


def compress_best_with_codecs(data: bytes, pi_bytes: bytes,
                              fast: bool = False, parallel: bool | None = None,
                              prune_k: int = 0):
    """min(π-архив, brotli-11, zstd-19) в обёртке PIARX — чтобы никогда не быть хуже."""
    blob, info = compress_best(data, pi_bytes, fast=fast, parallel=parallel,
                               prune_k=prune_k)
    pi_info = dict(info)                     # конфиг π-пути до сравнения с классикой
    cands = {"pi": len(blob)}
    best = (blob, 0, info)
    try:
        import brotli
        b = brotli.compress(data, quality=11)
        cands["brotli-11"] = len(b)
        if len(b) < len(best[0]):
            best = (b, 1, {"fmt": "brotli-11"})
    except Exception:                        # noqa: BLE001
        pass
    try:
        import zstandard as zstd
        z = zstd.ZstdCompressor(level=19).compress(data)
        cands["zstd-19"] = len(z)
        if len(z) < len(best[0]):
            best = (z, 2, {"fmt": "zstd-19"})
    except Exception:                        # noqa: BLE001
        pass
    payload, codec, info = best
    out = MAGIC_X + bytes((codec,)) + payload
    info = dict(info)
    info["candidates"] = cands               # размеры всех вариантов (для отчёта --best)
    info["wrapper"] = {0: "pi", 1: "brotli", 2: "zstd"}[codec]
    if codec != 0:
        info["pi_info"] = pi_info          # конфиг π-пути (для --collect / обучения)
    return out, info


def decompress_any(blob: bytes, pi_bytes: bytes | None = None) -> bytes:
    """Распаковка и π-архивов (v6/v6b/v6c/v6d), и обёртки PIARX."""
    if blob.startswith(MAGIC_X):
        codec = blob[len(MAGIC_X)]
        payload = blob[len(MAGIC_X) + 1:]
        if codec == 0:
            return decompress_best(payload, pi_bytes)
        if codec == 1:
            import brotli
            return brotli.decompress(payload)
        if codec == 2:
            import zstandard as zstd
            return zstd.ZstdDecompressor().decompress(payload)
        raise ValueError(f"неизвестный кодек {codec}")
    return decompress_best(blob, pi_bytes)


def decompress_best(blob: bytes, pi_bytes: bytes | None = None) -> bytes:
    if blob.startswith(v6d.MAGIC):
        h = v6d.peek_header(blob)
        name = NAMES[h["const_id"]] if h["const_id"] < len(NAMES) else "pi"
        D = h["D"]
        if name == "pi" and pi_bytes is not None and len(pi_bytes) >= D:
            buf = pi_bytes[:D]
        else:
            buf = get_constant(name, D)[:D]
        return v6d.decode(blob, [buf])
    if blob.startswith(MAGIC_C):
        h = v6c.peek_header(blob)
        name = NAMES[h["const_id"]] if h["const_id"] < len(NAMES) else "pi"
        D = h["D"]
        if name == "pi" and pi_bytes is not None and len(pi_bytes) >= D:
            buf = pi_bytes[:D]
        else:
            buf = get_constant(name, D)[:D]
        return v6c.decode(blob, [buf] * h["K"])
    if blob.startswith(MAGIC_B):
        p = len(MAGIC_B)
        D, p = v6c._rv(blob, p)
        if pi_bytes is None or len(pi_bytes) < D:
            pi_bytes = get_constant("pi", D)
        return v6b.decode(blob, pi_bytes[:D])
    raise ValueError("неизвестный формат (не PIARC v6b/v6c)")
