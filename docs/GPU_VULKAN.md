# Vulkan compute на Fury X (RADV) — рабочий путь для GPU-поиска в π

## Что выяснилось про GPU

| путь | статус на машине (25.12.2026) |
|---|---|
| OpenCL (rusticl) | платформа есть, **0 устройств** (Fiji/gfx803 не отдаётся) |
| OpenCL (Clover, mesa.icd) | устройств нет (clinfo пуст) |
| OpenCL (AMD ROCm) | `/opt/rocm-7.0.3` — только компиляторы (amdclang), нет hipcc/libamdhip64/rocminfo |
| **Vulkan (RADV FIJI)** | ✅ **работает**: `AMD Radeon R9 Fury Series (RADV FIJI)`, driver Mesa 26.3.3 |
| CUDA | NVIDIA G73 (2006) — nouveau, без CUDA |

Значит для Fury X практичный путь — **Vulkan compute** (RADV), а не OpenCL.
`src/gpu_backend.py` теперь определяет Vulkan-устройства через `vulkaninfo --summary`
и выбирает их (`backend="vulkan"`).

## Что сделано

`tools/vulkan_pi_search/`:

| файл | что |
|---|---|
| `find4.comp` | GLSL compute-шейдер: скользящее 4-hex окно по π, маска 65536 значений, atomicAdd в список позиций |
| `main.cpp` | минимальный Vulkan-хост (без внешних библиотек, только `-lvulkan`): instance → physical device → compute queue → storage buffers → pipeline → dispatch → readback |
| `find4.spv` | скомпилированный шейдер (`glslangValidator -V find4.comp -o find4.spv`) |
| `vk_find4` | собранный бинарник (`g++ -O2 -std=c++17 main.cpp -lvulkan -o vk_find4`) |
| `verify_gpu.py` | сверка результата GPU с CPU-подсчётом |

## Замер (1M hex-цифр π, 7 549 needles из random.bin)

```
device: AMD Radeon R9 Fury Series (RADV FIJI) (type 2, 3 queue families)
GPU hits: 115115 за 0.0011 с (892.3 МБ/с)
```

CPU-подсчёт: **115115** — совпадает точно.

## Использование из Python

```python
from gpu_backend import gpu_info, select_device, vulkan_search_4hex

print(gpu_info())          # покажет [vulkan] AMD Radeon R9 Fury Series (RADV FIJI)
res = vulkan_search_4hex(pi_hex, needles)   # [hits] или None, если Vulkan недоступен
```

## Сборка / запуск

```bash
cd tools/vulkan_pi_search
glslangValidator -V find4.comp -o find4.spv
g++ -O2 -std=c++17 main.cpp -lvulkan -o vk_find4
./vk_find4 find4.spv /tmp/pi_hex.txt /tmp/needles.txt
```

## Что дальше по GPU

1. Расширить ядро: сразу считать длину максимального совпадения (несколько
   проходов или расширение на CPU после отбора кандидатов) — тогда GPU выдаёт
   готовые stretches, а не только 4-граммы.
2. Перенести на GPU поиск по 10⁹ hex-цифр (≈1 ГБ): при 890 МБ/с это ~1–2 с.
3. Vulkan-путь для генерации π (Chudnovsky на GPU) — отдельная задача,
   сейчас генерация идёт на CPU (MPFR/GMP) или на Kaggle.
