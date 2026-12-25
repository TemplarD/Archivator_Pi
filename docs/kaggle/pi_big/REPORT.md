# Kaggle: эксперимент с большими π (10M hex-цифр)

- Ноутбук: `tools/kaggle/pi_big/kernel.py` (push: `kaggle kernels push -p tools/kaggle/pi_big`)
- Кернел: https://www.kaggle.com/code/templard/pi-big-experiments (private)
- Статус: `KernelWorkerStatus.COMPLETE`, время работы 43.5 с
- Артефакты: `docs/kaggle/pi_big/results.json`, `pi-big-experiments.log`

## Что считали

1. Генерация 10 000 000 hex-цифр π (MPFR `const_pi` + масштабирование `16^n`).
2. Проверка нормальности: chi² частот hex-цифр (16 корзин), десятичных (10 корзин,
   отдельные 1M), пар hex-цифр (256 корзин).
3. Поиск совпадений: greedy longest-match по индексу 4-hex → позиции,
   на трёх синтетических датасетах по 64 КБ: random / low-entropy (только цифры) / текст.

## Результаты

### Время

| шаг | с |
|---|---:|
| генерация 10M hex-цифр π | 22.2 |
| генерация 1M decimal-цифр | 0.11 |
| построение индекса (10M) | 6.42 |
| весь ноутбук | 43.5 |

### Нормальность

| тест | chi²/dof | вывод |
|---|---:|---|
| hex-цифры, 10M | 0.755 (dof 15) | согласуется с равномерностью |
| decimal-цифры, 1M | 0.612 (dof 9) | согласуется |
| пары hex-цифр, 10M | 0.888 (dof 255), все 256 пар встречаются | согласуется |

### Поиск совпадений (D = 10M hex-цифр, C = log2(D)/8 = 2.907 Б/ссылка)

| датасет | orig | stretches | matched | покрытие | max hex | saving (сырой) | saving % | с |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| random_64k | 65 536 | 26 701 | 65 535 | 100 % | 8 | 1188 Б | 1.81 % | 2.2 |
| lowent_64k | 65 536 | 26 276 | 65 535 | 100 % | 8 | 1315 Б | 2.01 % | 1.6 |
| text_64k | 65 536 | 24 758 | 65 536 | 100 % | 6 | 1495 Б | 2.28 % | 1.0 |

`saving` = Σ max(0, b − C) — без стоимости обрамления (gap/длина), см. локальный
`_exp_entropy_framing.py`: с энтропийным кодированием обрамления при D=1M hex-π
получается text_utf8 +2.52 %, text_repeated +2.39 %, low_entropy +0.36 %.

### Теория vs факт

| L (hex) | P(L) = 1−exp(−D/16^L), D=10M |
|---:|---:|
| 4 | 1.0 |
| 6 | 0.449 |
| 8 | 0.002326 |
| 10 | 9e-06 |
| 12 | ~0 |

Максимальные найденные совпадения (8 hex = 4 байта) согласуются с P(8)≈0.0023:
на 64 КБ (~16k позиций) ожидается ~38 матчей длиной ≥ 8 hex.

## Как повторить

```bash
export PATH="$PATH:$HOME/.local/bin"
cd tools/kaggle/pi_big
kaggle kernels push -p .                       # запуск
kaggle kernels status templard/pi-big-experiments
kaggle kernels output templard/pi-big-experiments -p ../../../docs/kaggle/pi_big
```

Токен: `~/.kaggle/access_token` (в git не попадает, лежит вне репозитория).
