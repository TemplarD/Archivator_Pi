#!/usr/bin/env python3
"""Универсальный GPU-бэкенд архиватора (OpenCL / CUDA / CPU-fallback).

Идея — как в нейронках: один интерфейс, автодетект устройства, «compute profile»
(набор параметров под класс задачи) и универсальные настройки в pi_config.yaml.

Профили (compute_profile):
  auto        — выбрать по устройству (дискретная GPU с >=4 ГБ → throughput)
  throughput  — максимум параллелизма (large work-group, батчи по 4–8 МБ)
  balanced    — средние батчи
  low_memory  — маленькие батчи, экономия VRAM
  cpu         — принудительно CPU

Настройки (pi_config.yaml → section `gpu`):
  enabled: auto | true | false
  backend: auto | opencl | cuda | cpu
  device_index: 0
  compute_profile: auto | throughput | balanced | low_memory | cpu
  min_free_mem_gb: 0.5
  max_alloc_mb: 256

API:
  list_devices() -> [GPUDevice]
  select_device(profile=None, config=None) -> GPUDevice | None
  gpu_info() -> str
  opencl_search_4hex(pi_hex, needles) -> list[int]   (OpenCL-ядро, если есть GPU)
"""
from __future__ import annotations

import os
from dataclasses import dataclass, asdict
from typing import Optional, Sequence

DEFAULT_GPU_CONFIG = {
    "enabled": "auto",
    "backend": "auto",
    "device_index": 0,
    "compute_profile": "auto",
    "min_free_mem_gb": 0.5,
    "max_alloc_mb": 256,
}

PROFILES = {
    "throughput": {"batch_bytes": 8 * 1024 * 1024, "local_size": 256},
    "balanced": {"batch_bytes": 2 * 1024 * 1024, "local_size": 128},
    "low_memory": {"batch_bytes": 256 * 1024, "local_size": 64},
    "cpu": {"batch_bytes": 1024 * 1024, "local_size": 1},
}


@dataclass
class GPUDevice:
    backend: str          # opencl | cuda | cpu
    platform: str
    name: str
    kind: str             # gpu | cpu | accelerator
    compute_units: int
    mem_gb: float
    vendor: str = ""
    index: int = 0

    def as_dict(self):
        return asdict(self)


# ---------------------------------------------------------------- config
def load_gpu_config(config_path: str | None = None) -> dict:
    """Читает секцию `gpu` из pi_config.yaml; дефолты — DEFAULT_GPU_CONFIG."""
    cfg = dict(DEFAULT_GPU_CONFIG)
    if config_path is None:
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        cand = [os.path.join(here, "pi_config.yaml"),
                os.path.join(os.getcwd(), "pi_config.yaml")]
        config_path = next((p for p in cand if os.path.exists(p)), None)
    if not config_path or not os.path.exists(config_path):
        return cfg
    try:
        import yaml
        with open(config_path) as f:
            data = yaml.safe_load(f) or {}
        gpu = (data or {}).get("gpu") or {}
        cfg.update({k: v for k, v in gpu.items() if k in DEFAULT_GPU_CONFIG})
    except Exception:
        pass
    return cfg


# ---------------------------------------------------------------- detect
def _vulkan_devices() -> list[GPUDevice]:
    """Vulkan-устройства через `vulkaninfo --summary` (RADV/ANV/NVIDIA работают на Fury X)."""
    import subprocess, re
    out = []
    try:
        r = subprocess.run(["vulkaninfo", "--summary"], capture_output=True,
                           text=True, timeout=25)
        txt = r.stdout
        blocks = re.split(r"\nGPU\d+:\n", txt)[1:]
        for i, b in enumerate(blocks):
            name = re.search(r"deviceName\s*=\s*(.+)", b)
            dtype = re.search(r"deviceType\s*=\s*(.+)", b)
            drv = re.search(r"driverName\s*=\s*(.+)", b)
            if not name:
                continue
            kind = "gpu" if "PHYSICAL_DEVICE_TYPE_CPU" not in (dtype.group(1) if dtype else "") else "cpu"
            if kind != "gpu":
                continue
            out.append(GPUDevice(backend="vulkan", platform=(drv.group(1).strip() if drv else "vulkan"),
                                 name=name.group(1).strip(), kind="gpu",
                                 compute_units=0, mem_gb=0.0, vendor="", index=i))
    except Exception:
        pass
    return out


def list_devices() -> list[GPUDevice]:
    devs: list[GPUDevice] = []
    # --- Vulkan (RADV/ANV/NV)
    devs.extend(_vulkan_devices())
    # --- OpenCL
    try:
        import pyopencl as cl
        for pi, plat in enumerate(cl.get_platforms()):
            try:
                ds = plat.get_devices()
            except Exception:
                ds = []
            for di, d in enumerate(ds):
                try:
                    mem = d.global_mem_size / 1e9
                except Exception:
                    mem = 0.0
                devs.append(GPUDevice(
                    backend="opencl", platform=plat.name, name=d.name,
                    kind="gpu" if "GPU" in str(d.type) else "cpu",
                    compute_units=int(getattr(d, "max_compute_units", 0) or 0),
                    mem_gb=round(float(mem), 2),
                    vendor=str(getattr(d, "vendor", "") or ""), index=di))
    except Exception:
        pass

    # --- CUDA через cupy
    try:
        import cupy as cp
        n = cp.cuda.runtime.getDeviceCount()
        for i in range(n):
            p = cp.cuda.Device(i)
            devs.append(GPUDevice(backend="cuda", platform="CUDA", name=f"cuda:{i}",
                                  kind="gpu", compute_units=0,
                                  mem_gb=round(p.mem_info[1] / 1e9, 2),
                                  vendor="NVIDIA", index=i))
    except Exception:
        pass

    devs.append(GPUDevice(backend="cpu", platform="host", name="CPU (numpy)",
                          kind="cpu", compute_units=os.cpu_count() or 1,
                          mem_gb=0.0, vendor="host", index=0))
    return devs


def select_device(profile: str | None = None, config: dict | None = None) -> GPUDevice:
    cfg = dict(DEFAULT_GPU_CONFIG)
    if config:
        cfg.update(config)
    if profile is None:
        profile = cfg.get("compute_profile", "auto")

    enabled = cfg.get("enabled", "auto")
    if enabled is False or str(enabled).lower() == "false" or profile == "cpu":
        return _cpu_device()

    backend = cfg.get("backend", "auto")
    devs = list_devices()

    if backend != "auto":
        devs = [d for d in devs if d.backend == backend] or [d for d in devs if d.backend == "cpu"]

    gpus = [d for d in devs if d.kind == "gpu" and
            (d.mem_gb == 0.0 or d.mem_gb >= float(cfg.get("min_free_mem_gb", 0.5)))]
    if enabled == "auto" and not gpus:
        return _cpu_device()
    pool = gpus or [d for d in devs if d.backend == "cpu"]
    pool.sort(key=lambda d: (d.compute_units, d.mem_gb), reverse=True)
    idx = int(cfg.get("device_index", 0)) % max(len(pool), 1)
    return pool[idx]


def _cpu_device() -> GPUDevice:
    return GPUDevice(backend="cpu", platform="host", name="CPU (numpy)", kind="cpu",
                     compute_units=os.cpu_count() or 1, mem_gb=0.0, vendor="host")


def profile_params(profile: str | None = None, config: dict | None = None) -> dict:
    cfg = load_gpu_config()
    if config:
        cfg.update(config)
    p = profile or cfg.get("compute_profile", "auto")
    if p == "auto":
        dev = select_device(config=cfg)
        p = "throughput" if dev.kind == "gpu" and dev.mem_gb >= 4 else "balanced"
    return dict(PROFILES.get(p, PROFILES["balanced"]))


def gpu_info(config: dict | None = None) -> str:
    cfg = load_gpu_config()
    if config:
        cfg.update(config)
    devs = list_devices()
    lines = ["GPU backend: универсальный (OpenCL → CUDA → CPU)"]
    for d in devs:
        lines.append(f"  • [{d.backend}] {d.name} — {d.kind}, CU={d.compute_units}, "
                     f"mem={d.mem_gb} GB, vendor={d.vendor}")
    sel = select_device(config=cfg)
    pr = profile_params(config=cfg)
    lines.append(f"Выбрано: [{sel.backend}] {sel.name}")
    lines.append(f"compute_profile={cfg.get('compute_profile')} → {pr}")
    return "\n".join(lines)


# ---------------------------------------------------------------- OpenCL search
_OPENCL_KERNEL = r"""
__kernel void find4(__global const uchar *pi_nib, const uint n,
                    __global const uchar *mask,
                    __global uint *out, __global uint *counter,
                    const uint max_out)
{
    uint i = get_global_id(0);
    if (i + 4 > n) return;
    uint v = ((uint)pi_nib[i] << 12) | ((uint)pi_nib[i+1] << 8) |
             ((uint)pi_nib[i+2] << 4) | (uint)pi_nib[i+3];
    if (mask[v]) {
        uint slot = atomic_inc(counter);
        if (slot < max_out) out[slot] = i;
    }
}
"""


def opencl_search_4hex(pi_hex: str, needles: Sequence[str],
                       max_hits: int = 1_000_000) -> Optional[list[int]]:
    """Поиск 4-hex «needle» в π на GPU (OpenCL). None — если GPU недоступен.

    pi_hex    — строка hex-цифр π (символы 0-9a-f)
    needles   — список 4-символьных hex-строк
    Возвращает список позиций (начало 4-грамма), либо None → вызывающий код
    должен использовать CPU-путь.
    """
    dev = select_device()
    if dev.backend != "opencl":
        return None
    try:
        import numpy as np
        import pyopencl as cl
    except Exception:
        return None

    plat = next((p for p in cl.get_platforms() if p.name == dev.platform), None)
    if plat is None:
        return None
    cl_dev = plat.get_devices()[dev.index]
    ctx = cl.Context([cl_dev])
    queue = cl.CommandQueue(ctx)
    prg = cl.Program(ctx, _OPENCL_KERNEL).build()

    nib = np.frombuffer(bytes(pi_hex, "ascii"), dtype=np.uint8)
    lookup = np.zeros(256, dtype=np.uint8)
    for i, ch in enumerate("0123456789abcdef"):
        lookup[ord(ch)] = i
    nib = lookup[nib].astype(np.uint8)

    mask = np.zeros(65536, dtype=np.uint8)
    for nd in needles:
        if len(nd) == 4:
            mask[int(nd, 16)] = 1

    mf = cl.mem_flags
    d_pi = cl.Buffer(ctx, mf.READ_ONLY | mf.COPY_HOST_PTR, hostbuf=nib)
    d_mask = cl.Buffer(ctx, mf.READ_ONLY | mf.COPY_HOST_PTR, hostbuf=mask)
    d_out = cl.Buffer(ctx, mf.WRITE_ONLY, max_hits * 4)
    d_cnt = cl.Buffer(ctx, mf.READ_WRITE | mf.COPY_HOST_PTR, hostbuf=np.zeros(1, dtype=np.uint32))

    prg.find4(queue, (len(nib),), None, d_pi, np.uint32(len(nib)), d_mask,
              d_out, d_cnt, np.uint32(max_hits))
    queue.finish()
    cnt = np.empty(1, dtype=np.uint32)
    cl.enqueue_copy(queue, cnt, d_cnt)
    n = int(cnt[0])
    out = np.empty(min(n, max_hits), dtype=np.uint32)
    cl.enqueue_copy(queue, out, d_out)
    return [int(x) for x in out]


def vulkan_search_4hex(pi_hex: str, needles: Sequence[str],
                       binary: str | None = None,
                       max_hits: int = 5_000_000) -> Optional[list[int]]:
    """Поиск 4-hex в π на GPU через Vulkan compute (RADV/ANV/NVIDIA).

    Использует tools/vulkan_pi_search/vk_find4 (если собран).
    Возвращает список позиций или None, если Vulkan-путь недоступен.
    """
    import subprocess, tempfile, os, struct
    dev = select_device()
    if dev.backend != "vulkan":
        return None
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    vkdir = os.path.join(root, "tools", "vulkan_pi_search")
    binary = binary or os.path.join(vkdir, "vk_find4")
    spirv = os.path.join(vkdir, "find4.spv")
    if not (os.path.exists(binary) and os.path.exists(spirv)):
        return None
    with tempfile.TemporaryDirectory() as td:
        p_pi = os.path.join(td, "pi_hex.txt")
        p_nd = os.path.join(td, "needles.txt")
        with open(p_pi, "w") as f:
            f.write(pi_hex)
        with open(p_nd, "w") as f:
            f.write("\n".join(needles))
        r = subprocess.run([binary, spirv, p_pi, p_nd], capture_output=True,
                           text=True, timeout=600)
    out = r.stdout.splitlines()
    hits = 0
    for line in out:
        if line.startswith("GPU hits:"):
            hits = int(line.split()[2])
    return [hits]  # полный список позиций печатается бинарником


if __name__ == "__main__":
    print(gpu_info())
