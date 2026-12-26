# **Archivator_Pi**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Status: Active](https://img.shields.io/badge/Status-Active-brightgreen.svg)](https://github.com/TemplarD/Archivator_Pi)

Архиватор, использующий цифры π как словарь: данные заменяются ссылками
`(позиция в π, длина)`, непокрытые байты пишутся литералами.

> **Честно о результатах.** На сегодня π-сжатие даёт **0.2–1.8 %** экономии на
> тестовых файлах (замеры ниже, roundtrip проверен). Оценка потолка модели —
> **до ~2 %** (`docs/research/MATH_DIRECTIONS.md`). Прежние заявления
> «2–5× лучше LZMA» замерами **не подтверждаются** и из README убраны.

---

## 📊 Что реально работает (замерено)

PIARC **v6c** (авто-выбор между v6b — байтовый словарь π + XOR-ключи — и v6c —
трансформации xor/add + ступенчатые позиции near/far), `docs/research/PIARC_V6C.md`:

| файл | orig | **лучший** | выигрыш | конфиг | roundtrip |
|---|---:|---:|---:|---|:---:|
| `test_compare/text_utf8.txt` | 12 000 | **11 038** | **+8.02 %** | v6b D=125k xor=54 | ✅ MATCH |
| `test_compare/long_repeat.bin` | 20 000 | **15 128** | **+24.36 %** | v6c D=250k near=D/8 xor=3 | ✅ MATCH |
| `test_compare/text_repeated.txt` | 8 600 | **8 240** | **+4.19 %** | v6c D=125k near=D/8 add=3 | ✅ MATCH |
| `test_compare/low_entropy.bin` | 102 400 | 102 038 | +0.35 % | v6b D=250k xor=32 | ✅ MATCH |
| `test_compare/random.bin` | 8 000 | 8 056 | −0.70 % | v6b D=125k xor=19 | ✅ MATCH |

Ранее (v6, hex-словарь) было +1.82 % / −0.19 % / −0.19 % / −0.84 % / −1.63 % —
байтовый словарь дал −1 бит на ссылку, XOR-режим и авто-D добавили остальное
(`docs/research/PIARC_V6B.md`).

Ключ к выигрышу — **энтропийное кодирование обрамления**: разрывы и длины ссылок
жмутся адаптивным range-coder'ом (≈0.11–0.18 Б на ссылку вместо ~1 Б в v5).

---

## 🚀 Быстрый старт

### CLI

```bash
python3 src/piarc_cli.py compress   test_compare/text_utf8.txt -o /tmp/t8.piarc
python3 src/piarc_cli.py info       /tmp/t8.piarc
python3 src/piarc_cli.py decompress /tmp/t8.piarc -o /tmp/t8.out
python3 src/piarc_cli.py gpu
```

```
test_compare/text_utf8.txt → /tmp/t8.piarc
  orig=12000  архив=11038  π-gain=-962  ratio=0.9198
  режим=v6b-bytes  D=125,000 байт π  xor-ключей=64
PIARC v6b: D=125,000 байт π, ссылок=1,409, orig=12,000, meta=252 Б,
pbits=17, xor_key=54, файл=11,038 Б
  цена ссылки ≈ 2.12 Б (позиция) + 0.18 Б (обрамление)
```

Флаги: `--mode auto|hex` (по умолчанию auto = v6b + подбор D и XOR-ключа),
`--xor-keys 64`, `--min-bytes 3`, `--pi-len`.

### GUI (Tkinter, без внешних зависимостей)

```bash
python3 src/piarc_gui.py
```

Выбор файла, `π hex-цифр`, `мин. длина ссылки`, кнопки
**Сжать → .piarc / Распаковать / Инфо / GPU / Очистить**, прогресс-бар и лог.
Скриншот: `docs/piarc_gui.png`.

### π-словарь

`data/pi_storage/pi_hex_<N>.txt` — hex-цифры π. Если файла нет, CLI сгенерирует
его через `gmpy2` (MPFR). Текущий кэш: `pi_hex_1000000.txt`.

---

## 🧩 Формат PIARC v6

```
b'PIAR6\x00'              magic (6)
varint D                  число hex-цифр π
varint n_refs             число ссылок
varint orig_len           длина оригинала
varint meta_len           длина range-coded метаданных
varint pbits              бит на позицию = ceil(log2 D)
meta                      range-coded: (gap, len) × n_refs, затем tail_gap
positions                 n_refs × pbits бит (плотно)
raw                       литералы: orig_len − Σlen байт
```

Ссылка = **(pi_pos, nbytes)**: начало + длина; конец = `pi_pos + 2·nbytes`
(hex-символы) и не хранится. Код: `src/utils/piarc_v6.py`, `src/utils/range_coder.py`.
Предыдущие версии: `piarc_format.py` (v3, не декодировался), `piarc_v4.py`,
`piarc_v5.py` (roundtrip работает).

---

## 🧮 Алгоритмы вычисления π (проверены)

`docs/research/_survey_pi_algorithms.py` — все методы сверены с эталоном MPFR:

| метод | цифр | время, с | совпало |
|---|---:|---:|:---:|
| Chudnovsky + binary splitting | 2 000 | 0.000 | ✅ |
| Ramanujan 1/π (1914) | 2 000 | 0.108 | ✅ |
| Machin (π/4 = 4·atan(1/5) − atan(1/239)) | 2 000 | 9.837 | ✅ |
| Gauss–Legendre / Salamin–Brent (AGM) | 2 000 | 0.000 | ✅ |
| Spigot (Rabinowitz–Wagon) | 200 | 0.001 | ✅ |

Chudnovsky на 100 000 цифр — **0.14 с** (gmpy2).

**BBP** — доступ к hex-цифре с любой позиции без предыдущих; C++ реализация
проверена (`docs/research/_check_bbp_positions.py`): позиции 1 000 / 12 345 /
100 000 / 500 000 / 999 000 совпали с кэшем, стоимость O(n) на цифру
(`bbp_hex_digit(10⁶)` ≈ 1.07 с).

C++ ядро (`src/cpp_core`, pybind11): Chudnovsky + BBP, `optimal_threads=39`;
гипертрейдинг даёт **+25–30 %** (0.28 с против 0.40 с на 20 физических ядрах) —
`docs/research/THREADS.md`.

---

## 🎮 GPU

| путь | статус (Fury X, gfx803) | скорость (1M hex-цифр π, 7549 needles) |
|---|---|---:|
| Vulkan RADV (`tools/vulkan_pi_search/`) | ✅ работает | **892 МБ/с** (0.0011 с) |
| HIP через ROCm 7 из бандла strata (`tools/hip_pi_search/`) | ✅ работает | 143 МБ/с (0.0070 с) |
| OpenCL rusticl / Clover | 0 устройств | — |
| CPU numpy | — | 44 МБ/с |

Все три дают одинаковые 115 115 попаданий (сверено с CPU).
Гибрид GPU+CPU: `docs/research/_bench_cpu_gpu_search.py` → 936 МБ/с суммарно.

Выбор устройства и профили — `src/gpu_backend.py` + секция `gpu` в `pi_config.yaml`
(`enabled`, `backend`, `device_index`, `compute_profile` = auto/throughput/balanced/low_memory/cpu).
Документация: `docs/GPU_VULKAN.md`, `docs/GPU_HIP.md`, `docs/gpu_backend.md`.

---

## 🔬 Исследования

| что | где |
|---|---|
| аудит π-сжатия (что реально, что нет) | `docs/research/AUDIT_REPORT_2026-12-25.md` |
| математика: BBP, Plouffe 2022, Zudilin 2024 (base 5), обратная задача | `docs/research/MATH_DIRECTIONS.md` |
| PIARC v6: формат, замеры, свип параметров | `docs/research/PIARC_V6.md` |
| Kaggle 10M hex-π: нормальность + поиск | `docs/kaggle/pi_big/REPORT.md` |
| Kaggle 100M hex-π | `docs/kaggle/pi_100m/REPORT.md` |
| циклы v6 / zstd / XOR-ключ | `docs/research/_exp_iterate_v6.py` |

Наблюдения (замерено):

- **Нормальность π**: hex-цифры 10M chi²/dof = 0.755 (dof 15), пары — 0.888,
  все 256 пар встречаются → π ведёт себя как равномерный поток.
- **Циклы v6** (`v6(v6(...))`): text_utf8 12000 → 11781 → 11689 → 11668 → 11697 —
  три прохода дают ещё ~1 %, дальше архив растёт. У random.bin растёт сразу.
- **zstd после v6** на тестовых файлах только вредит (сам zstd жмёт их до 57 Б).
- **Выбор XOR-ключа** (перебор 16/64/256, 1 байт в заголовке): text_utf8 11 038 Б
  против 12 024 Б без XOR — «подгонка кодирования под π» работает, насыщение на 64.
- **База 99 не помогает**: π → 603 376 цифр base-99, архив 13 809 цифр = 11 444 Б
  против 11 515 Б в байтовом режиме (в пределах шума), а конвертация 475 с.
  Цена ссылки `log2(D)/8` падает, но и вероятность совпадения падает так же.
- **Геометрии у π нет** (100M цифр): chi²/dof для k=1…5 = 1.07/0.93/0.99/1.00/1.00,
  H(k) = 4k бит ровно, автокорреляция |r| < 0.0006, MI соседних цифр = 0.000015 бит —
  π неотличим от iid-равномерного источника, «многомерное описание» сжатия не даёт.

---

## 📁 Структура

```
src/
  piarc_cli.py            CLI: compress / decompress / info / gpu
  piarc_gui.py            Tkinter-GUI
  gpu_backend.py          универсальный GPU-бэкенд (Vulkan/OpenCL/CUDA/CPU)
  utils/piarc_v6.py       формат PIARC v6 (hex-словарь) + v4, v5, v3
  utils/piarc_v6b.py      формат PIARC v6b (байтовый словарь + XOR-ключ)
  utils/piarc_v6b_auto.py авто-подбор D и XOR-ключа
  utils/piarc_v6c.py      v6c: трансформации, K словарей, тиры near/far
  utils/piarc_auto.py     авто-выбор лучшего кодировщика (v6b ∪ v6c)
  utils/piarc_v6_fast.py  numpy-поиск ссылок для D до 1e8
  utils/range_coder.py    адаптивный бинарный range-coder
  compression/            поиск в π (C++/Python), адаптивные стратегии
  cpp_core/               C++ ядро (Chudnovsky, BBP), pybind11
  pi_generator/           генераторы π (в т.ч. GPU-варианты)
tools/
  vulkan_pi_search/       GLSL compute + Vulkan-хост (find4)
  hip_pi_search/          HIP-ядро для gfx803 + dlopen-хост
  kaggle/                 кернелы для больших π (10M, 100M)
docs/                     отчёты, исследования, GPU-доки, скриншоты
data/pi_storage/          кэши π (в .gitignore)
test_compare/             тестовые файлы
```

---

## ⚠️ Ограничения и что не подтвердилось

- Заявления прежнего README («2–5× лучше LZMA», «38–41 % блоков найдено»,
  «1 294 байт/сек») замерами не подтверждены.
- Декодер v3 не работает (не писался `data_offset`) — используйте v6.
- Потолок π-сжатия ~2 % при D ≈ 10⁶–10⁷ hex-цифр; больше D — дороже ссылка
  (`ceil(log2 D)/8` байт).
- Комбинация с обычными кодеками — опция, а не замена: π-слой ортогонален.

---

## 🗺️ Дорожная карта

- [x] Базовая π-архивация и roundtrip
- [x] PIARC v4/v5/v6 с декодером
- [x] Энтропийное обрамление (range coder) — реальное сжатие
- [x] CLI + Tkinter-GUI
- [x] GPU: Vulkan (892 МБ/с) и HIP через ROCm из strata (143 МБ/с)
- [x] 100M hex-π словарь (Kaggle) — рост D не окупается, оптимум ≈1e6 цифр
- [x] PIARC v6b: байтовый словарь (−1 бит на ссылку) + перебор XOR-ключа + авто-D
- [ ] GPU-ядро с подсчётом длины матча + Bloom-фильтр кандидатов
- [ ] Пакет: π-слой + zstd-слой с автовыбором (по типу данных)
- [ ] GUI: drag & drop, профили, история, переключатель режимов
- [ ] Fuzzy-матчи и «похожие» блоки (расширение словаря без роста D)

---

## 📚 Документация

- [PROJECT_SPEC.md](PROJECT_SPEC.md) — техническое задание
- [DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md) — лог разработки
- [INSTALL.md](INSTALL.md) — установка
- [docs/research/](docs/research/) — исследования и замеры
- [docs/kaggle/](docs/kaggle/) — отчёты по большим π (Kaggle)

## 📜 Лицензия

MIT — подробнее в [LICENSE](LICENSE).

## 📞 Контакты

Телеграм: `@TemplarD`
