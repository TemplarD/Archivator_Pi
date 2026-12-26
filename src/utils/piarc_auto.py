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
try:
    from . import v6c_fast as fastidx
except Exception:                      # numpy недоступен — fallback на dict-поиск
    fastidx = None
from .piarc_consts import NAMES, available, get_constant

MAGIC_B = v6b.MAGIC
MAGIC_C = v6c.MAGIC
D_OPTS = (125_000, 250_000)


def compress_best(data: bytes, pi_bytes: bytes, fast: bool = False):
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

    cache: dict[tuple[int, int], tuple[bytes, tuple]] = {}

    def get(name: str, ci: int, D: int):
        key = (ci, D)
        if key not in cache:
            buf = pi_bytes[:D] if (name == "pi" and len(pi_bytes) >= D) \
                else get_constant(name, D)
            buf = buf[:D]
            idx = fastidx.build_index(buf) if fastidx else v6c.index3(buf)
            cache[key] = (buf, idx)
        return cache[key]

    def cand(ci: int, name: str, D: int, near: int, kind: str, prm: int):
        buf, idx = get(name, ci, D)
        if len(buf) < D:
            return None
        d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
        if fastidx:
            refs = fastidx.find_refs_np(d, buf, idx, near)
        else:
            refs = v6c.find_refs(d, [buf], [idx], near=near)
        blob = v6c.encode_refs(d, [buf], refs, near=near,
                               tf_kind=v6c.TF_KINDS[kind], tf_param=prm,
                               const_id=ci)
        return blob, {"fmt": "v6c", "const": name, "D": D, "near": near,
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

    # --- стадия 3: доводка шагом 1
    if not fast:
        for ci, name in top:
            for D in D_OPTS:
                for near in (D, D // 8):
                    for kind in ("xor", "add"):
                        for prm in range(0, 64):
                            r = cand(ci, name, D, near, kind, prm)
                            if r is not None and len(r[0]) < len(best[0]):
                                best = r

    # --- стадия 4: скан параметра 0..255 по всем top-константам (шаг 8),
    #     затем точный шаг 1 по 4 лучшим различным конфигам
    if not fast:
        st4 = []
        for ci, name in top:
            for D in D_OPTS:
                for near in (D, D // 8):
                    for kind in ("xor", "add"):
                        for prm in range(0, 256, 8):
                            r = cand(ci, name, D, near, kind, prm)
                            if r is None:
                                continue
                            st4.append((len(r[0]), ci, name, D, near, kind))
                            if len(r[0]) < len(best[0]):
                                best = r
        st4.sort(key=lambda x: x[0])
        refined = set()
        for _s, ci, name, D, near, kind in st4:
            key = (ci, name, D, near, kind)
            if key in refined:
                continue
            refined.add(key)
            for prm in range(0, 256):
                r = cand(ci, name, D, near, kind, prm)
                if r is not None and len(r[0]) < len(best[0]):
                    best = r
            if len(refined) == 4:
                break
    return best


def decompress_best(blob: bytes, pi_bytes: bytes | None = None) -> bytes:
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
