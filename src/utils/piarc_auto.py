"""Авто-выбор лучшего кодировщика: v6b (байты+XOR) или v6c (трансформации+тиры).

compress_best() перебирает разумный набор конфигураций и возвращает
(blob, info) с минимальным размером. decompress_best() определяет формат по magic.
"""
from __future__ import annotations

from . import piarc_v6b as v6b
from . import piarc_v6c as v6c

MAGIC_B = v6b.MAGIC
MAGIC_C = v6c.MAGIC


def compress_best(data: bytes, pi_bytes: bytes, fast: bool = False):
    """Возвращает (blob, info). fast=True — меньше вариантов (для больших файлов)."""
    best = None

    # --- v6b: байтовый словарь + XOR-ключи
    key_opts = (1, 16) if fast else (1, 16, 64)
    for D in (125_000, 250_000, 500_000):
        if D > len(pi_bytes):
            continue
        for keys in key_opts:
            blob = v6b.encode(data, pi_bytes[:D], xor_keys=keys)
            if best is None or len(blob) < len(best[0]):
                best = (blob, {"fmt": "v6b", "D": D, "xor_keys": keys})

    # --- v6c: трансформации (xor/add) + near/far тиры
    step = 4 if fast else 1
    for D in (125_000, 250_000):
        if D > len(pi_bytes):
            continue
        pi = pi_bytes[:D]
        idx = v6c.index3(pi)
        for near in (D, D // 8):
            for kind in ("xor", "add"):
                for prm in range(0, 64, step):
                    d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
                    refs = v6c.find_refs(d, [pi], [idx], near=near)
                    blob = v6c.encode_refs(d, [pi], refs, near=near,
                                           tf_kind=v6c.TF_KINDS[kind],
                                           tf_param=prm)
                    if best is None or len(blob) < len(best[0]):
                        best = (blob, {"fmt": "v6c", "D": D,
                                       "near": near, "tf": f"{kind}={prm}"})
    return best


def decompress_best(blob: bytes, pi_bytes: bytes) -> bytes:
    if blob.startswith(MAGIC_C):
        p = len(MAGIC_C)
        K, p = v6c._rv(blob, p)
        D, p = v6c._rv(blob, p)
        return v6c.decode(blob, [pi_bytes[:D]] * K)
    if blob.startswith(MAGIC_B):
        p = len(MAGIC_B)
        D, p = v6c._rv(blob, p)
        return v6b.decode(blob, pi_bytes[:D])
    raise ValueError("неизвестный формат (не PIARC v6b/v6c)")
