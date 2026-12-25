# GPU-бэкенд архиватора (универсальный)

`src/gpu_backend.py` — один интерфейс для любой видеокарты:
OpenCL (AMD/Intel/NVIDIA) → CUDA (cupy) → CPU-fallback.

## Настройки (pi_config.yaml, секция `gpu`)

```yaml
gpu:
  enabled: auto              # auto | true | false
  backend: auto              # auto | opencl | cuda | cpu
  device_index: 0
  compute_profile: auto      # auto | throughput | balanced | low_memory | cpu
  min_free_mem_gb: 0.5
  max_alloc_mb: 256
```

Профили (`compute_profile`) задают размер батча и локального work-group:

| профиль | batch_bytes | local_size |
|---|---:|---:|
| throughput | 8 МБ | 256 |
| balanced | 2 МБ | 128 |
| low_memory | 256 КБ | 64 |
| cpu | 1 МБ | 1 |

## API

```python
from gpu_backend import gpu_info, list_devices, select_device, profile_params

print(gpu_info())                    # что найдено и что выбрано
dev = select_device()                # GPUDevice (backend, name, CU, mem)
params = profile_params()            # {'batch_bytes': ..., 'local_size': ...}
```

OpenCL-ядро поиска 4-hex в π: `opencl_search_4hex(pi_hex, needles)` —
возвращает список позиций или `None`, если GPU недоступен (тогда CPU-путь).

## Статус на текущей машине (25.12.2026)

- `lspci`: AMD Fiji [Radeon R9 FURY] (PCI 1002:7300, драйвер amdgpu) + NVIDIA G73 (nouveau)
- OpenCL ICD: `rusticl` (Mesa) + `mesa.icd`; `clinfo -l` → `Platform #0: rusticl`,
  **0 устройств** (rusticl пока не отдаёт gfx803/Fiji)
- поэтому `select_device()` → `[cpu] CPU (numpy)`, CU=40 — graceful fallback работает

Чтобы включить GPU на Fury X: нужен рабочий OpenCL-рантайм для gfx803
(amd/ROCm — Fiji не поддерживается новыми версиями; варианты: старый `amd-app-sdk`
/ `mesa-opencl-icd` Clover или Windows-драйвер Adrenalin с OpenCL). После этого
`select_device()` сам выберет устройство, менять код не нужно.
