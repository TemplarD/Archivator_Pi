# HIP-путь на gfx803 через ROCm из strata (работает)

## Что нашлось

Локальная модель Qwen4 запускается через **strata** (`~/.config/systemd/user/strata-qwen4.service`
→ `/media/templard/NVME_Walram_NTFS/AI/servers/strata/strata-gfx803/strata-v0.2.37-gfx803/`).
В бандле лежит **свой ROCm 7 для gfx803**:

```
runtime/lib/libamdhip64.so.7.16.26385   HIP runtime
runtime/lib/libhsa-runtime64.so.1.21.0  HSA runtime
runtime/lib/librocblas.so.5  + rocblas/library/gfx803/*.hsaco
runtime/lib/llvm/                        LLVM-библиотеки
```

`run-strata.sh` запускает бинарь через свой ld-linux с `--library-path`
(lib, lib/llvm/lib, lib/rocm_sysdeps/lib, lib/sys) и `ROCBLAS_TENSILE_LIBPATH=.../rocblas/library/gfx803`.

## Проверка: HIP работает

`hipInit(0)` → 0, `hipGetDeviceCount` → **1 device** (Fury X через gfx803).
Значит ROCm-рантайм из strata годится и для наших ядер.

## Как собрать своё ядро под gfx803 (без HIP-заголовков)

HIP-заголовков в системе нет (`hip_runtime.h` отсутствует), но `amdclang++` из
`/opt/rocm-7.0.3/bin` компилирует под gfx803. Обходимся без заголовков:

```bash
# 1. компиляция (kernel объявлен как __attribute__((global)), индексы — __builtin_amdgcn_*)
amdclang++ -x hip --offload-arch=gfx803 --cuda-device-only -nogpuinc -nogpulib -c find4.hip -o find4.o
# 2. извлечь device-часть из clang-offload-bundle
clang-offload-bundler --unbundle --type=o --targets=hipv4-amdgcn-amd-amdhsa--gfx803 \
    --input=find4.o --output=find4.hsaco
```

Важно: `ld.lld -m elf64_amdgcn` НЕ работает (unknown emulation);
в clang-драйвере используется `lld -flavor gnu -m elf64_amdgpu`, но для
`--cuda-device-only -c` достаточно unbundle — объект уже готов к загрузке.

Хост: `tools/hip_pi_search/hip_find4.cpp` — dlopen `libamdhip64.so.7`,
`hipModuleLoadData` → `hipModuleGetFunction("find4")` → `hipModuleLaunchKernel`.

Запуск:
```bash
S=/media/templard/NVME_Walram_NTFS/AI/servers/strata/strata-gfx803/strata-v0.2.37-gfx803/runtime
LD_LIBRARY_PATH=$S/lib:$S/lib/rocm_sysdeps/lib HIP_LIB=$S/lib/libamdhip64.so.7 \
  ./hip_find4 find4.hsaco /tmp/pi_hex.txt /tmp/needles.txt
```

## Замеры (1M hex-цифр π, 7549 needles)

| путь | время | МБ/с | hits |
|---|---:|---:|---:|
| Vulkan RADV (`vk_find4`) | 0.0011 с | **892** | 115115 |
| HIP gfx803 (`hip_find4`) | 0.0070 с | 143 | 115115 |
| CPU numpy | 0.0227 с | 44 | 115115 |

Все три сходятся по числу попаданий (115115).

## Гибрид GPU+CPU

`docs/research/_bench_cpu_gpu_search.py`: если делить поток между GPU и CPU,
суммарная пропускная способность 892 + 44 = 936 МБ/с (GPU берёт 95.3 %,
CPU 4.7 %) — т.е. +5 % к чистому Vulkan; для HIP-пути 143 + 44 = 187 МБ/с.
Вывод: GPU-часть доминирует, CPU полезен как «второй поток» и на случай
отсутствия GPU; гибрид реализован как рекомендация по разбиению диапазона.
