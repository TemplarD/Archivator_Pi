# **Archivator_Pi**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Status: Active](https://img.shields.io/badge/Status-Active-brightgreen.svg)](https://github.com/TemplarD/Archivator_Pi)

Архиватор, использующий цифры π как словарь: данные заменяются ссылками
`(позиция в π, длина)`, непокрытые байты пишутся литералами.

> **Честно о результатах.** На тестовых файлах π-сжатие даёт от **+96 %** до
> **+99.4 %** экономии (дедупликация позиций + биграммы + LZ-мета; roundtrip проверен).
> Но **brotli-11/zstd-19 на этих же файлах всё равно меньше** (17–218 Б против 130–1536 Б):
> наши тестовые файлы — синтетические повторы, и классический LZ77 покрывает и литералы.
> Поэтому CLI по умолчанию считает и π-архив, и brotli, и zstd, и берёт минимальное
> (обёртка `PIARX`, 1 байт кодека) — архиватор никогда не хуже лучшего из классических.
> Случайные данные не жмёт никто (−0.7 %). Оценка потолка модели для «чистого» hex-словаря —
> [`docs/research/MATH_DIRECTIONS.md`](docs/research/MATH_DIRECTIONS.md). Прежние заявления
> «2–5× лучше LZMA» замерами **не подтверждаются** и из README убраны.

---

## 📊 Что реально работает (замерено)

PIARC **v6d** (v6c + дедупликация позиций ссылок; авто-поиск: константы π, 2π, π/2, π²,
√2, e, φ, ln2 × трансформации xor/add × тиры near/far × D),
[`docs/research/V6D_REPORT.md`](docs/research/V6D_REPORT.md),
[`docs/research/PIARC_V6C.md`](docs/research/PIARC_V6C.md):

| файл | orig | **лучший** | выигрыш | конфиг | roundtrip |
|---|---:|---:|---:|---|:---:|
| [`test_compare/long_repeat.bin`](test_compare/long_repeat.bin) | 20 000 | **130** | **+99.35 %** | v6d+LZ 2π D=250k add=45 | ✅ MATCH |
| [`test_compare/text_utf8.txt`](test_compare/text_utf8.txt) | 12 000 | **233** | **+98.06 %** | v6d+LZ 2π D=125k add=88 | ✅ MATCH |
| [`test_compare/text_repeated.txt`](test_compare/text_repeated.txt) | 8 600 | **219** | **+97.45 %** | v6d+LZ π D=250k xor=106 | ✅ MATCH |
| [`test_compare/low_entropy.bin`](test_compare/low_entropy.bin) | 102 400 | **970** | **+99.05 %** | v6d+LZ, прунер top-8 (проводник 192 класса); полный скан 1 246 Б | ✅ MATCH |
| [`test_compare/random.bin`](test_compare/random.bin) | 8 000 | 8 056 | −0.70 % | v6b π D=125k xor=64 | ✅ MATCH |

Почему v6d дал такой скачок: позиции ссылок почти всегда **одна и та же** (у `long_repeat`
4 999 ссылок указывают на одну позицию π, у `text_utf8` — 2 уникальные, у `text_repeated` — 3).
v6d хранит таблицу уникальных позиций + индекс (0 бит при одной позиции), а не 18 бит на ссылку.

### Где π реально сильнее brotli/zstd (собственная ниша)

Данные, производные от π (срезы, их xor/add-«шифры», мозаика из кусков π) классические
кодеки **не жмут вообще** — они неотличимы от случайных, а π-архиватору достаточно указать
позицию. Замер (`docs/research/_exp_niche_big.py`), словарь D = 4 МБ байт π:

| данные | orig | **π-архив** | brotli-11 | zstd-19 |
|---|---:|---:|---:|---:|
| срез π (4 КБ) | 4 096 | **250** | 4 100 | 4 106 |
| тот же срез, xor 0x5A | 4 096 | **250** | 4 100 | 4 106 |
| мозаика из 24 кусков π (12 КБ) | 12 288 | **612** | 12 292 | 12 298 |

CLI: `piarc compress <file>` — по умолчанию **наш π-формат** (v6d); `--best` — отдельный режим
«выбрать лучший»: сравнить с brotli-11 и zstd-19 и взять минимальный (обёртка `PIARX`);
`--deep 4000000` (глубина словаря; для обычных файлов
побеждает D=125–250k, для π-данных — глубокий словарь). Проверено:
`4096 Б срез π xor 90 → 249 Б, ratio 0.0608, roundtrip OK`.

Ранее (v6, hex-словарь) было +1.82 % / −0.19 % / −0.19 % / −0.84 % / −1.63 % —
байтовый словарь дал −1 бит на ссылку, XOR-режим и авто-D добавили остальное
([`docs/research/PIARC_V6B.md`](docs/research/PIARC_V6B.md)).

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
Сжатие идёт через авто-выбор (`compress_best`: v6c/v6b + константы + трансформации),
в логе печатается выбранный конфиг и результат roundtrip. Проверено под xvfb
([`docs/research/_gui_smoke.py`](docs/research/_gui_smoke.py)): text_repeated 8 600 → 8 039, roundtrip OK.
Скриншот: [`docs/piarc_gui.png`](docs/piarc_gui.png).

### π-словарь

`data/pi_storage/pi_hex_<N>.txt` — hex-цифры π. Если файла нет, CLI сгенерирует
его через `gmpy2` (MPFR). Текущие кэши: [`data/pi_storage/pi_hex_1000000.txt`](data/pi_storage/pi_hex_1000000.txt),
[`data/pi_storage/pi_hex_2000000.txt`](data/pi_storage/pi_hex_2000000.txt), [`data/pi_storage/pi_hex_100000000.txt`](data/pi_storage/pi_hex_100000000.txt)
(100M цифр с Kaggle, ~100 МБ; все они в `.gitignore`).
Константы (2π, e, ln2, √2, φ, π/2, π²) кэшируются рядом: `data/pi_storage/const_*.bin`.

---

## 🧩 Форматы PIARC

Ссылка = **(позиция, длина)**: начало + число байт; конец = `pos + len` и не хранится.
Общее у всех версий: разрывы и длины жмутся адаптивным бинарным range-coder'ом
([`src/utils/range_coder.py`](src/utils/range_coder.py)), литералы пишутся как есть.

### v6c — основной ([`src/utils/piarc_v6c.py`](src/utils/piarc_v6c.py), magic `PIAR6C\0`)

```
magic 'PIAR6C\0'
varint K            число словарей (сейчас всегда 1)
varint D            размер словаря в байтах
varint near         граница «ближнего» тира позиций
varint n_refs, orig_len, meta_len
byte tf_kind        преобразование данных: 0 none, 1 xor, 2 add, 3 rot
byte tf_param       параметр преобразования (0..255)
byte const_id       какая константа-словарь: 0=π, 1=2π, 2=π/2, 3=π², 4=√2, 5=e, 6=φ, 7=ln2
meta                range-coded (gap, len) × n_refs + tail_gap
positions           на ссылку: 1 бит «тир» + (near_bits | full_bits) бит
raw                 литералы: orig_len − Σlen байт
```

Отбор ссылок — по цене: принимаем, если `8·b > cost_bits + 4`
(`cost = 1 + bits позиции`, для дальнего тира — больше бит, поэтому туда попадают
только длинные матчи).

### v6b — байтовый словарь + XOR ([`src/utils/piarc_v6b.py`](src/utils/piarc_v6b.py), magic `PIAR6B\0`)

То же, но без тиров и констант: `D`, `n_refs`, `orig_len`, `meta_len`, `pbits`,
`xor_key` (перебор 1/16/64 ключей), затем meta/positions/raw.

### v6 — hex-словарь ([`src/utils/piarc_v6.py`](src/utils/piarc_v6.py), magic `PIAR6\0`)

```
varint D (hex-цифры), n_refs, orig_len, meta_len, pbits
meta (range-coded) | positions (n_refs × pbits бит) | raw
```

### Ранние версии

[`src/utils/piarc_v4.py`](src/utils/piarc_v4.py), [`src/utils/piarc_v5.py`](src/utils/piarc_v5.py) — рабочий roundtrip, без энтропийного
обрамления; [`src/utils/piarc_format.py`](src/utils/piarc_format.py) (v3) — не декодировался (`data_offset` не писался).

Авто-выбор лучшего формата и конфигурации: [`src/utils/piarc_auto.py`](src/utils/piarc_auto.py)
(`compress_best` / `decompress_best`), numpy-индекс для поиска — [`src/utils/v6c_fast.py`](src/utils/v6c_fast.py).

---

## 🧮 Алгоритмы вычисления π (проверены)

[`docs/research/_survey_pi_algorithms.py`](docs/research/_survey_pi_algorithms.py) — все методы сверены с эталоном MPFR:

| метод | цифр | время, с | совпало |
|---|---:|---:|:---:|
| Chudnovsky + binary splitting | 2 000 | 0.000 | ✅ |
| Ramanujan 1/π (1914) | 2 000 | 0.108 | ✅ |
| Machin (π/4 = 4·atan(1/5) − atan(1/239)) | 2 000 | 9.837 | ✅ |
| Gauss–Legendre / Salamin–Brent (AGM) | 2 000 | 0.000 | ✅ |
| Spigot (Rabinowitz–Wagon) | 200 | 0.001 | ✅ |

Chudnovsky на 100 000 цифр — **0.14 с** (gmpy2).

**BBP** — доступ к hex-цифре с любой позиции без предыдущих; C++ реализация
проверена ([`docs/research/_check_bbp_positions.py`](docs/research/_check_bbp_positions.py)): позиции 1 000 / 12 345 /
100 000 / 500 000 / 999 000 совпали с кэшем, стоимость O(n) на цифру
(`bbp_hex_digit(10⁶)` ≈ 1.07 с).

C++ ядро ([`src/cpp_core`](src/cpp_core), pybind11): Chudnovsky + BBP, `optimal_threads=39`;
гипертрейдинг даёт **+25–30 %** (0.28 с против 0.40 с на 20 физических ядрах) —
[`docs/research/THREADS.md`](docs/research/THREADS.md).

---

## 🎮 GPU

| путь | статус (Fury X, gfx803) | скорость (1M hex-цифр π, 7549 needles) |
|---|---|---:|
| Vulkan RADV ([`tools/vulkan_pi_search/`](tools/vulkan_pi_search/)) | ✅ работает | **892 МБ/с** (0.0011 с) |
| HIP через ROCm 7 из бандла strata ([`tools/hip_pi_search/`](tools/hip_pi_search/)) | ✅ работает | 143 МБ/с (0.0070 с) |
| OpenCL rusticl / Clover | 0 устройств | — |
| CPU numpy | — | 44 МБ/с |

Все три дают одинаковые 115 115 попаданий (сверено с CPU).
Гибрид GPU+CPU: [`docs/research/_bench_cpu_gpu_search.py`](docs/research/_bench_cpu_gpu_search.py) → 936 МБ/с суммарно.

Выбор устройства и профили — [`src/gpu_backend.py`](src/gpu_backend.py) + секция `gpu` в [`pi_config.yaml`](pi_config.yaml)
(`enabled`, `backend`, `device_index`, `compute_profile` = auto/throughput/balanced/low_memory/cpu).
Документация: [`docs/GPU_VULKAN.md`](docs/GPU_VULKAN.md), [`docs/GPU_HIP.md`](docs/GPU_HIP.md), [`docs/gpu_backend.md`](docs/gpu_backend.md).

---

## 🔬 Исследования

Полный индекс документации: **[docs/README.md](docs/README.md)**.

| что | где |
|---|---|
| аудит π-сжатия (что реально, что нет) | [`docs/research/AUDIT_REPORT_2026-12-25.md`](docs/research/AUDIT_REPORT_2026-12-25.md) |
| математика: BBP, Plouffe 2022, Zudilin 2024 (base 5), обратная задача | [`docs/research/MATH_DIRECTIONS.md`](docs/research/MATH_DIRECTIONS.md) |
| PIARC v6: формат, замеры, свип параметров | [`docs/research/PIARC_V6.md`](docs/research/PIARC_V6.md) |
| PIARC v6b: байтовый словарь, XOR, авто-D | [`docs/research/PIARC_V6B.md`](docs/research/PIARC_V6B.md) |
| PIARC v6c: константы, трансформации, тиры, авто-поиск | [`docs/research/PIARC_V6C.md`](docs/research/PIARC_V6C.md) |
| потоки: HT +25–30 % | [`docs/research/THREADS.md`](docs/research/THREADS.md) |
| Kaggle 10M hex-π: нормальность + поиск | [`docs/kaggle/pi_big/REPORT.md`](docs/kaggle/pi_big/REPORT.md) |
| Kaggle 100M hex-π | [`docs/kaggle/pi_100m/REPORT.md`](docs/kaggle/pi_100m/REPORT.md) |
| циклы v6 / zstd / XOR-ключ | [`docs/research/_exp_iterate_v6.py`](docs/research/_exp_iterate_v6.py) |
| сверка README с замерами | `python3 docs/research/_verify_readme.py` |

Наблюдения (замерено):

- **Генератор π (`tools/pi_gen/`)**: наш C-код на GMP (Chudnovsky + бинарное расщепление)
  считает **10⁹ hex-цифр за 913.6 с** (500 МБ), а 100M — за **61.1 с** (против 388 с у
  `gmpy2.const_pi()`, который к тому же падает выше ~4·10⁸ бит точности). Масштабирование:
  пул независимых генераций по NUMA-узлам (`pool.sh`, 2 узла / 40 ядер) даёт ×1.86–3.95
  пропускной способности; потоки на одном π пользы не дают (Консилиумы №22–26).

- **Трансформации**: `xor` (байт), `add` (байт) и **`mul`** — умножение big-endian u64-слов
  на нечётное m по модулю 2⁶⁴ (биекция; обратная — умножение на `pow(m, -1, 1<<64)`).
  На `low_entropy.bin` `mul=75` даёт **90 546 Б** против 95 339 у лучшего `xor`
  (`docs/research/_exp_mul.py`, Консилиумы №20–21).

- **Нормальность π**: hex-цифры 10M chi²/dof = 0.755 (dof 15), пары — 0.888,
  все 256 пар встречаются → π ведёт себя как равномерный поток.
- **Циклы v6** (`v6(v6(...))`): text_utf8 12000 → 11781 → 11689 → 11668 → 11697 —
  три прохода дают ещё ~1 %, дальше архив растёт. У random.bin растёт сразу.
- **zstd после v6** на тестовых файлах только вредит (сам zstd жмёт их до 57 Б).
- **Трансформации + константы** (1 байт вида, 1 байт параметра, 1 байт `const_id`):
  text_utf8 12 024 → **10 815** (ln2, xor=60), text_repeated 8 628 → **8 039** (π, add=162),
  long_repeat 20 029 → **11 399** (2π, add=45, near=D) — «подгонка кодирования под π» работает;
- **Флаг тира не пишется, когда `near == D`** (все позиции «ближние»): −625 Б на long_repeat
  (12 024 → 11 399, +43.01 %), −201 Б на low_entropy (→ 101 837, +0.55 %). Формат не менялся:
  декодер знает D и near из заголовка.
- **Полный перебор покрытия (DP) не даёт ничего** при текущем распределении матчей: все матчи
  ровно 3 байта, конкуренции длин нет → жадный разбор оптимален (`docs/research/_exp_dp_parse.py`,
  Δ = 0 Б на всех 4 файлах). «Склейка» ссылок (следующая ссылка продолжает предыдущую в π)
  не встречается ни разу (0 %) → бит «продолжение» бесполезен.
- **Несколько констант сразу** (K=2,3) и склеенный словарь — не дают (индекс словаря
  `log2 K` бит съедает выгоду); выгоднее одна константа на архив.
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
  utils/v6c_fast.py       numpy-индекс: searchsorted-срезы кандидатов
  utils/piarc_consts.py   константы-словари: π, 2π, π/2, π², √2, e, φ, ln2
  utils/piarc_auto.py     авто-выбор лучшего кодировщика (v6b ∪ v6c, 4 стадии)
  utils/piarc_v6_fast.py  numpy-поиск ссылок (hex-словарь) для D до 1e8
  utils/range_coder.py    адаптивный бинарный range-coder
  compression/            поиск в π (C++/Python), адаптивные стратегии
  cpp_core/               C++ ядро (Chudnovsky, BBP), pybind11
  pi_generator/           генераторы π (в т.ч. GPU-варианты)
tools/
  vulkan_pi_search/       GLSL compute + Vulkan-хост (find4)
  hip_pi_search/          HIP-ядро для gfx803 + dlopen-хост
  kaggle/                 кернелы для больших π (10M, 100M)
docs/README.md            индекс всей документации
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
- [x] Fuzzy-матчи оценены: при D=50 МБ покрытие 100 %, но ссылка 35.6 бит против 32 бит → не окупается
- [x] π-слой поверх архиваторов проверен: только оверхед (+21…+58 Б), random 1–4 МБ −0.16 % → комбинация плюса не даёт
- [x] Полный перебор покрытия (DP по всем вариантам) — жадный разбор и так оптимален: все матчи 3 Б; «склейка» ссылок 0 %
- [x] Флаг тира не пишется при `near == D`: long_repeat 12 024 → **11 399** (+43.01 %), low_entropy → **101 837** (+0.55 %)
- [ ] Оптимизация ссылок — идеи к проверке: 3-й тир с адаптивной моделью вместо 1 бита; арифметическое кодирование позиций вместо `ceil(log2 D)` бит (−0.07 бит/ссылка); общий поток gap+len+pos вместо раздельных; «reuse предыдущей позиции» как 1-битный флаг; 2-проходное обучение модели на первом проходе
- [ ] GPU-ядро с подсчётом длины матча + Bloom-фильтр кандидатов
- [ ] GUI: drag & drop, профили, история, переключатель констант/режимов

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
