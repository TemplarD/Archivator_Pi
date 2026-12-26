"""Авто-выбор лучшего кодировщика: v6b (байты+XOR) и v6c (константы × трансформации × тиры).

Поиск в 3 стадии (чтобы не гонять тысячи вариантов):
  1) грубо: все константы × тиры × xor с шагом 4 (fast: 16);
  2) точечно: топ-2 константы × тиры × (xor|add) × оба D, шаг 4;
  3) финиш (не fast): step=1 по параметру лучшего вида.
Плюс baseline v6b (байтовый словарь π + перебор XOR-ключей).
"""
from __future__ import annotations

from . import piarc_v6b as v6b
from . import piarc_v6c as v6c
from .piarc_consts import NAMES, available, get_constant

MAGIC_B = v6b.MAGIC
MAGIC_C = v6c.MAGIC
D_OPTS = (125_000, 250_000)


def _cand(data, pi, idx, D, near, kind, prm, ci, name):
    d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
    refs = v6c.find_refs(d, [pi], [idx], near=near)
    blob = v6c.encode_refs(d, [pi], refs, near=near,
                           tf_kind=v6c.TF_KINDS[kind], tf_param=prm,
                           const_id=ci)
    return blob, {"fmt": "v6c", "const": name, "D": D, "near": near,
                  "tf": f"{kind}={prm}"}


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

    cache: dict[tuple[int, int], tuple[bytes, dict]] = {}

    def get(name: str, ci: int, D: int):
        key = (ci, D)
        if key not in cache:
            buf = pi_bytes[:D] if (name == "pi" and len(pi_bytes) >= D) \
                else get_constant(name, D)
            buf = buf[:D]
            cache[key] = (buf, v6c.index3(buf))
        return cache[key]

    names = available()
    step1 = 16 if fast else 4

    # --- стадия 1: все константы × тиры × xor
    cands = []
    for ci, name in enumerate(names):
        pi, idx = get(name, ci, 125_000)
        if len(pi) < 125_000:
            continue
        for near in (125_000, 125_000 // 8):
            for prm in range(0, 64, step1):
                blob, info = _cand(data, pi, idx, 125_000, near, "xor", prm, ci, name)
                cands.append((len(blob), ci, name, near, blob, info))
                if len(blob) < len(best[0]):
                    best = (blob, info)
    cands.sort(key=lambda x: x[0])

    # --- стадия 2: топ-2 константы, xor|add, оба D и тира
    top = []
    seen = set()
    for size, ci, name, near, blob, info in cands:
        if name in seen:
            continue
        seen.add(name)
        top.append((ci, name))
        if len(top) == 2:
            break
    # π участвует всегда (у неё лучшие шансы с add-трансформацией)
    if 0 not in seen:
        top.append((0, "pi"))

    st2 = []
    step2 = 8 if fast else 4
    for ci, name in top:
        for D in D_OPTS:
            pi, idx = get(name, ci, D)
            if len(pi) < D:
                continue
            for near in (D, D // 8):
                for kind in ("xor", "add"):
                    for prm in range(0, 64, step2):
                        blob, info = _cand(data, pi, idx, D, near, kind, prm, ci, name)
                        st2.append((len(blob), ci, name, D, near, kind, blob, info))
                        if len(blob) < len(best[0]):
                            best = (blob, info)
    st2.sort(key=lambda x: x[0])

    # --- стадия 3: доводка шагом 1 — все (константа из top) × (kind) × (near)
    if not fast and top:
        for ci, name in top:
            for D in D_OPTS:
                pi, idx = get(name, ci, D)
                if len(pi) < D:
                    continue
                for near in (D, D // 8):
                    for kind in ("xor", "add"):
                        for prm in range(0, 64):
                            blob, info = _cand(data, pi, idx, D, near, kind,
                                               prm, ci, name)
                            if len(blob) < len(best[0]):
                                best = (blob, info)
    # --- стадия 4: полный скан параметра трансформации 0..255 для лучшего конфига
    if not fast and best[1].get("fmt") == "v6c":
        info = best[1]
        name = info["const"]
        ci = NAMES.index(name) if name in NAMES else 0
        D, near = info["D"], info["near"]
        kind = info["tf"].split("=")[0]
        pi, idx = get(name, ci, D)
        for prm in range(0, 256):
            blob, inf = _cand(data, pi, idx, D, near, kind, prm, ci, name)
            if len(blob) < len(best[0]):
                best = (blob, inf)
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
