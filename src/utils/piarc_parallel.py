"""Параллельный полный скан авто-поиска (multiprocessing, fork).

Полный перебор `константа × D × тир × вид трансформации × параметр 0..255` — это
8 × 2 × 2 × 2 × 256 = 32768 кандидатов. Последовательно это 30–60 с на файл,
на 32 форк-воркерах — единицы секунд, зато перебор становится честно полным
(сейчас в piarc_auto сканируются только top-3 константы).

Словари и индексы строятся один раз в родителе и наследуются детьми через fork
(copy-on-write), поэтому по IPC передаются только короткие заявки и ответы.
"""
from __future__ import annotations

import multiprocessing as mp
import os

from . import piarc_v6c as v6c
from . import piarc_v6d as v6d
from .piarc_consts import NAMES, get_constant

try:
    from . import v6c_fast as fastidx
except Exception:                                  # noqa: BLE001
    fastidx = None

D_OPTS = (125_000, 250_000)
KINDS = ("xor", "add", "mul")      # mul: умножение блока (u64) на нечётное m mod 2^64                      # rot измерено бесполезным
VARIANTS = ((3, None, 24), (2, 11.0, 4))    # (k, ref_cost, max_cands)
_CTX: dict = {}


def _worker(job):
    """Оценка одного кандидата: (размер, формат). Пробуем k=3 и k=2 (биграммы)."""
    ci, name, D, near, kind, prm = job
    data = _CTX["data"]
    buf = _CTX["dicts"][(name, D)]
    if kind == "rot" and prm % 8 == 0:
        return (1 << 30, "skip")
    d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
    best_size, best_fmt = 1 << 30, "skip"
    for k, rcost, mc in VARIANTS:
        if k != 3:
            continue        # биграммы слишком дороги в полном скане — только на финале
        idx = _CTX["idxs"][(name, D, k)]
        if fastidx is not None:
            refs = fastidx.find_refs_np(d, buf, idx, near, ref_cost=rcost, k=k,
                                        max_cands=mc)
        else:
            refs = v6c.find_refs(d, [buf], [idx], near=near)
        if k == 3:
            blob = v6c.encode_refs(d, [buf], refs, near=near,
                                   tf_kind=v6c.TF_KINDS[kind], tf_param=prm, const_id=ci)
            if len(blob) < best_size:
                best_size, best_fmt = len(blob), "v6c"
        b2 = v6d.encode_refs(d, [buf], refs, near=near,
                             tf_kind=v6c.TF_KINDS[kind], tf_param=prm, const_id=ci)
        if len(b2) < best_size:
            best_size, best_fmt = len(b2), "v6d"
    return (best_size, best_fmt)


def compress_best(data: bytes, pi_bytes: bytes, workers: int | None = None,
                  kinds=KINDS, d_opts=D_OPTS, names=None,
                  prune_k: int = 0, prune_threshold: int = 0):
    """Полный скан всех констант × D × тиров × трансформаций × параметров.

    prune_k > 0 — сначала пробуем только top-k конфигов от нейросети-проводника
    (src/ml/guide.py); если архив получился больше prune_threshold — фолбэк на полный скан
    (правило консилиума №4: проводник никогда не ухудшает результат).
    """
    names = tuple(names) if names else NAMES
    dicts = {}
    for name in names:
        for D in d_opts:
            if name == "pi" and len(pi_bytes) >= D:
                buf = pi_bytes[:D]
            else:
                buf = get_constant(name, D)[:D]
            dicts[(name, D)] = buf
    idxs = {(name, D, k): fastidx.build_index(buf, k)
            for (name, D), buf in dicts.items() for k in (3, 2)}

    cfgs = None
    job_names = names
    if prune_k:
        try:
            from ml.guide import Guide            # src/ml/guide.py (torch опционален)
            cands = Guide().predict(data, k=prune_k)
            if cands:
                if len(cands[0]) == 3:            # классы (const, kind, prm)
                    job_names = tuple(dict.fromkeys(
                        c[0] for c in cands if c[0] in names))
                    cfgs = [(c[1], c[2]) for c in cands
                            if c[1] in kinds and c[0] in names]
                else:                             # классы (kind, prm)
                    cfgs = [c for c in cands if c[0] in kinds]
                if not cfgs:
                    job_names, cfgs = names, None
        except Exception:                          # noqa: BLE001
            cfgs = None

    if cfgs:
        jobs = [(names.index(name), name, D, near, kind, prm)
                for name in job_names
                for D in d_opts
                for near in (D, D // 8)
                for kind, prm in cfgs]
    else:
        jobs = [(ci, name, D, near, kind, prm)
                for ci, name in enumerate(names)
                for D in d_opts
                for near in (D, D // 8)
                for kind in kinds
                for prm in (range(1, 256, 2) if kind == "mul" else range(256))]

    _CTX.clear()
    _CTX.update(data=data, dicts=dicts, idxs=idxs)

    n_w = workers or max(1, min(32, (os.cpu_count() or 4) - 2))
    ctx = mp.get_context("fork")
    with ctx.Pool(n_w) as pool:
        sizes = pool.map(_worker, jobs, chunksize=32)
    best_i = min(range(len(sizes)), key=lambda i: sizes[i][0])
    order = sorted(range(len(sizes)), key=lambda i: sizes[i][0])[:16]

    # финальное кодирование топ-16 кандидатов с обоими вариантами (k=3 и биграммы k=2):
    # ранжирование по k=3 теряло лучший биграммный конфиг (Консилиум №6, text_utf8 439→235 Б)
    best_size = 1 << 30
    blob, info = b"", {}
    for rank, ji in enumerate(order):
        ci, name, D, near, kind, prm = jobs[ji]
        buf = dicts[(name, D)]
        d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
        for k, rcost, mc in VARIANTS:
            if k == 2 and len(data) > 50_000 and rank >= 4:
                continue        # на больших файлах биграммы дороги — только для топа
            idx = idxs[(name, D, k)]
            if fastidx is not None:
                refs = fastidx.find_refs_np(d, buf, idx, near, ref_cost=rcost, k=k,
                                            max_cands=mc)
            else:
                refs = v6c.find_refs(d, [buf], [idx], near=near)
            for cand_blob, cand_fmt in (
                    (v6c.encode_refs(d, [buf], refs, near=near,
                                     tf_kind=v6c.TF_KINDS[kind], tf_param=prm,
                                     const_id=ci), "v6c"),
                    (v6d.encode_refs(d, [buf], refs, near=near,
                                     tf_kind=v6c.TF_KINDS[kind], tf_param=prm,
                                     const_id=ci), "v6d")):
                if len(cand_blob) < best_size:
                    best_size = len(cand_blob)
                    blob, fmt = cand_blob, cand_fmt
                    info = {"fmt": fmt, "const": name, "D": D, "near": near,
                            "tf": f"{kind}={prm}", "k": k,
                            "parallel": True, "jobs": len(jobs)}
    if cfgs:
        # правило консилиума №4: промах проводника → честный полный скан.
        # prune_threshold=0 → относительный порог: 2 % файла (но не меньше 64 Б).
        thr = prune_threshold if prune_threshold > 0 else max(64, len(data) // 50)
        if len(blob) > thr:
            return compress_best(data, pi_bytes, workers=workers, kinds=kinds,
                                 d_opts=d_opts, names=names, prune_k=0)

    # baseline v6b (байтовый словарь π + XOR-ключи) — иногда лучше (random.bin)
    from . import piarc_v6b as v6b
    for D in (125_000, 250_000):
        for keys in (1, 16, 64):
            b = v6b.encode(data, pi_bytes[:D], xor_keys=keys)
            if len(b) < best_size:
                best_size = len(b)
                blob, fmt = b, "v6b"
                info = {"fmt": "v6b", "const": "pi", "D": D, "xor_keys": keys,
                        "parallel": True, "jobs": len(jobs)}
    return blob, info
