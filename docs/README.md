# Документация Archivator_Pi

Индекс всех отчётов, исследований и замеров. Всё в репозитории, обновляется
вместе с кодом.

## Отчёты по формату и сжатию

| документ | что внутри |
|---|---|
| [../ROADMAP.md](../ROADMAP.md) | дорожная карта консилиума: учёные / архитекторы / инженеры, 5 фаз |
| [research/V6D_REPORT.md](research/V6D_REPORT.md) | **Фаза 1**: профиль архива, дедупликация позиций (v6d), +99 % на long_repeat |
| [research/MASKS.md](research/MASKS.md) | маски: страйд, spaced seeds, алфавитные — все три в минусе |
| [research/AUDIT_REPORT_2026-12-25.md](research/AUDIT_REPORT_2026-12-25.md) | аудит π-сжатия: что реально работает, что нет, приоритеты P0–P3 |
| [research/PIARC_V6.md](research/PIARC_V6.md) | формат v6 (hex-словарь), range coder, свип параметров, циклы v6, скан D |
| [research/PIARC_V6B.md](research/PIARC_V6B.md) | v6b: байтовый словарь π (−1 бит на ссылку), XOR-режим, авто-D |
| [research/PIARC_V6C.md](research/PIARC_V6C.md) | v6c: константы (2π, e, ln2…), трансформации xor/add, тиры near/far, авто-поиск, numpy-индекс |
| [research/MATH_DIRECTIONS.md](research/MATH_DIRECTIONS.md) | BBP (проверен), Plouffe 2022, Zudilin 2024 (base 5), обратная задача, потолок |

## Железо и GPU

| документ | что внутри |
|---|---|
| [research/THREADS.md](research/THREADS.md) | 20 физических ядер vs 39 HT: +25–30 % от гипертрейдинга |
| [GPU_VULKAN.md](GPU_VULKAN.md) | Vulkan RADV на Fury X: шейдер find4, 892 МБ/с |
| [GPU_HIP.md](GPU_HIP.md) | HIP через ROCm 7 из бандла strata: 143 МБ/с, сборка без HIP-заголовков |
| [gpu_backend.md](gpu_backend.md) | универсальный бэкенд: детект Vulkan/OpenCL/CUDA/CPU, compute-профили |
| [piarc_gui.png](piarc_gui.png) | скриншот Tkinter-интерфейса |

## Kaggle (большие π)

| документ | что внутри |
|---|---|
| [kaggle/pi_big/REPORT.md](kaggle/pi_big/REPORT.md) | 10M hex-цифр π: генерация 22 с, нормальность chi²/dof 0.755 |
| [kaggle/pi_100m/REPORT.md](kaggle/pi_100m/REPORT.md) | 100M hex-цифр: 422 с, chi²/dof 1.072; скан D → оптимум ≈ 10⁶ |

## Модели и ранние исследования

| документ | что внутри |
|---|---|
| [research/pi_search_research.md](research/pi_search_research.md) | первое исследование поиска в π |
| [research/pi_algo_research.md](research/pi_algo_research.md) | идеи алгоритмов и их статус |
| [research/piarc_format_detailed.md](research/piarc_format_detailed.md) | подробное описание формата PIARC |
| [research/pi-compression-strategies.md](research/pi-compression-strategies.md) | стратегии π-сжатия |
| research/pi_theory_limit.png, research/pi_breakeven.png | графики потолка и точки окупаемости |

## Раскладка тестов и бенчмарков

| где | что |
|---|---|
| `tests/chudnovsky/`, `tests/multi_thread/`, `tests/performance_tests/`, `tests/search_engine/`, `tests/compression_tests/` | штатные тесты генерации π, многопоточности, поиска и сжатия |
| `tests/formats/` | roundtrip-тесты форматов: `_test_format_v3.py`, `_test_v4_roundtrip.py`, `_test_v5_roundtrip.py`, `_verify_roundtrip.py` |
| `tests/bbp/` | проверки BBP: `_test_bbp.py`, `_test_bbp2.py`, `_test_bbp_cpp.py`, `_test_bbp_large.py`, `debug_bbp.py` |
| `tests/legacy/` | старые интеграционные прогоны (`simple_test.py`, `test_binary_pi.py`, `test_working_extraction.py`, `test_1M_pi_cache.py`, `test_adaptive_compression.py`) |
| `tools/bench/` | бенчмарки: `_codec_bench.py`, `_compare_all.py`, `_final_bench.py`, `_gen_test_files.py`, `thread_info.py` |

## Скрипты замеров (`docs/research/`)

Ключевые (остальные — там же, по именам):

| скрипт | что измеряет |
|---|---|
| `_survey_pi_algorithms.py` | 5 методов π (Chudnovsky, Ramanujan, Machin, AGM, Spigot) vs MPFR |
| `_check_bbp_positions.py` | BBP: 16 hex-цифр с позиций 0…999 000 против кэша |
| `_bench_threads.py` | потоки: 5/10/20/30/39 (и `taskset` на физические ядра) |
| `_bench_cpu_gpu_search.py` | GPU (Vulkan/HIP) vs CPU numpy, гибрид |
| `_test_v6.py`, `_test_v6b.py`, `_test_v6b_auto.py`, `_test_v6c_auto.py`, `_test_final_consts.py` | замеры архивов по форматам |
| `_exp_base.py` | гипотеза «99-ричная система» (выигрыша нет) |
| `_exp_pi_geometry.py` | многомерность/геометрия π (энтропия ровно 4 бит/цифру) |
| `_exp_iterate_v6.py` | циклы v6, zstd поверх, XOR-ключ |
| `_exp_constants.py`, `_exp_multi_const.py`, `_exp_param255.py` | константы как словари, K констант сразу, полный скан параметра |
| `_exp_chunks.py` | по-чанковая адаптация (хуже) |
| `_scan_D_v6.py`, `_test_v6_100m.py` | скан размера словаря D (оптимум ≈125–250k байт) |
| `_verify_readme.py` | сверка README с реальными замерами |
