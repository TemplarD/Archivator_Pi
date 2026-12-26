# PIARC v6 — реальное π-сжатие (энтропийное обрамление)

Код: `src/utils/piarc_v6.py`, `src/utils/range_coder.py`, CLI `src/piarc_cli.py`.

## Что нового против v5

- разрывы (`gap`) и длины ссылок кодируются **адаптивным бинарным range-coder'ом**
  (11-битные вероятности, унарная бит-длина + мантисса) — вместо 1-битного флага и varint;
- позиции — плотный поток по `ceil(log2 D)` бит (при D=1e6 → 20 бит = 2.5 Б);
- литералы (непокрытые байты) — как есть;
- ссылка = (pi_pos, nbytes); конец = pos + 2*nbytes в hex-символах.

Реальный замер (hex-π 1M, `min_bytes=3`) — `docs/research/_test_v6.py`:

| файл | orig | архив | π-gain | ratio | roundtrip |
|---|---:|---:|---:|---:|---|
| text_utf8.txt | 12 000 | 11 781 | **−219 Б** | 0.9818 | ✅ MATCH |
| text_repeated.txt | 8 600 | 8 584 | **−16 Б** | 0.9981 | ✅ MATCH |
| long_repeat.bin | 20 000 | 20 023 | +23 Б | 1.0011 | ✅ MATCH |
| random.bin | 8 000 | 8 130 | +130 Б | 1.0163 | ✅ MATCH |
| low_entropy.bin | 102 400 | 103 259 | +859 Б | 1.0084 | ✅ MATCH |

Это **первое подтверждённое сжатие именно за счёт π** без предсжатия.

## Разбор по частям (text_utf8.txt)

`piarc_cli info`:

```
D=1,000,000 hex-цифр π, ссылок=600, orig=12,000, meta=66 Б, pbits=20, файл=11,781 Б
цена ссылки ≈ 2.50 Б (позиция) + 0.11 Б (обрамление)
```

Обрамление обошлось в **0.11 Б на ссылку** (66 байт на 600 ссылок) вместо ~1 Б у v5 —
это и дало выигрыш (без него ссылки были убыточны).

## Свип параметров (`docs/research/_sweep_v6.py`)

| min_bytes | text_utf8 | text_repeated | low_entropy |
|---:|---:|---:|---:|
| 2 | +3118 Б | +1794 Б | +25009 Б |
| **3** | **−219 Б** | **−16 Б** | +859 Б |
| 4 | +22 Б | +22 Б | +24 Б |

`max_match_hex` (32/64/128) на результат не влияет — ограничение не срабатывает.
Вывод: `min_bytes=3` оптимально; ссылки на 2 байта вредны (съедают позиции и ломают
последующие совпадения).

## CLI

```bash
python3 src/piarc_cli.py compress test_compare/text_utf8.txt -o /tmp/t8.piarc
python3 src/piarc_cli.py info /tmp/t8.piarc
python3 src/piarc_cli.py decompress /tmp/t8.piarc -o /tmp/t8.out
python3 src/piarc_cli.py gpu
```

Пример вывода:

```
test_compare/text_utf8.txt → /tmp/t8.piarc
  orig=12000  архив=11781  π-gain=-219  ratio=0.9818  (π: 1000000 hex-цифр)
```

## Ограничения

- π-словарь: `data/pi_storage/pi_hex_<N>.txt`; если нет — генерируется через gmpy2.
- Локально, без внешних сервисов (Kaggle — только для исследований).
- Экономия пока 0.2–1.8 % — потолок модели ~0.7–1.9 % (см. `MATH_DIRECTIONS.md`).
