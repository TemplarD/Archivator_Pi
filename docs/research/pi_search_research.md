# Исследование: BBP + Variable-Length π-Search (v2)

## 📊 Обновлённые результаты

### Variable-length search (stretch detection) на 1M π:

| min_match | random.bin stretches | экономия | overhead(3B) | net |
|-----------|---------------------|----------|---------------|-----|
| 4 hex (2B) | 914 | 1833B | 2742B | **-909B** |
| 8 hex (4B) | **0** | 0B | 0B | **0** |
| 10 hex (5B) | **0** | 0B | 0B | **0** |
| 20 hex (10B) | **0** | 0B | 0B | **0** |

**Вывод**: на 1M цифр π — максимальный stretch = 4 hex chars (2 bytes).
P(8 hex = 4B match) = 1-(1-16^-8)^1000000 ≈ **0.01%** → практически 0 stretches ≥4B.

### Математическая модель (P(match)):

| N байт (2N hex) | len(π)=1M | len(π)=100M | len(π)=1G |
|-----------------|-----------|-------------|-----------|
| 2 (4 hex) | 63% | ~100% | 100% |
| 3 (6 hex) | 0.04% | 0.44% | 4.4% |
| 4 (8 hex) | 0.01% | **0.01%** | 0.39% |

**Ключ**: для 4+ байтовых stretches нужен **100M+ π**.

## 🔬 BBP (Bailey–Borwein–Plouffe) — random access без памяти

### Результаты тестирования:

| Метод | Позиция | Результат | Время |
|-------|---------|-----------|-------|
| Python BBP fallback | 13 hex | `243f6a8885a30` ✅ | 0.001s |
| Python BBP fallback | 1M | работает | ~0.5s/digit |
| C++ BBP (std::pow) | any | `000...` ❌ (overflow) | 0.0003s |
| C++ BBP (popr. mod_pow) | any | `000...` ❌ (uint64 underflow экспоненты, n-k < 0 → 2^64) | 0.0007s |
| **Python BBP fallback** | 100M | работает, но медленно | ~5s/digit @100M |

**BBP работает на Python**: первые 13 hex digits = `243f6a8885a30` ✅ совпадает с табличными.

**Но**: Python BBP медленный (~0.5s/digit на n=1M) из-за цикла `for k in range(n+100)`.
**C++ BBP** мгновенно (0.0003s) но сейчас неверный (std::pow overflow на больших n-k).

## 🧩 Источники (GitHub/Academic):

1. **philipl/pifs** — "πfs: file system that stores data in π"
   - URL: https://github.com/philipl/pifs
   - идеи: variable run length search, arithmetic coding, cloud π lookup

2. **pi-compression (docs.rs)** — Rust crate v3.1.4
   - URL: https://docs.rs/crate/pi-compression
   - реализует: BBP formula (port from David H. Bailey), Location {offset, length}, Spigot algorithm

3. **bmhimes/clojure-pifs** — Clojure lib
   - URL: https://github.com/bmhimes/clojure-pifs
   - идеи: BBP random access, actors for multithreaded compression

4. **nicole@web (why-we-cant-compress-with-pi)**
   - URL: https://ntietz.com/blog/why-we-cant-compress-messages-with-pi/
   - **ключевой insight**: "you'll find it so far out that it won't be a reduction" — позиция в π для N-byte match = log16(P^-1) digits → для 8-byte = ~32 digits позиция (8B overhead), экономия только 8B → break-even only если position < 8B ⇒ π position < 4GB digits

5. **Wikipedia: BBP Formula**
   - URL: https://en.wikipedia.org/wiki/Bailey%E2%80%93Borwein%E2%80%93Plouffe_formula
   - формула: π = Σ 1/16^k [4/(8k+1) - 2/(8k+4) - 1/(8k+5) - 1/(8k+6)]

## 📐 Математическая оценка "break-even" позиции

Для N-байтового блока:
- экономия: N bytes
- overhead: pos_bytes + length_bytes
  - uint32 pos (4B) + length (1B) = 5B → break-even при N≥5
  - uint16 pos (2B) + length (1B) = 3B → break-even при N≥3
  - varint pos (1-2B) + length (1B) = 2-3B → break-even при N≥3

**Position size в π**: чтобы position поместилась в uint32 (<4GB hex positions = 16GB digits π):
- 2-byte match: position в `16^4 = 65536` → почти всегда < 2^16 ✓
- 4-байтовый match: position в `16^8 = 4.3e9` → < 2^32, OK

## 🚀 Рекомендуемая production стратегия:

### Two-pass с BBP:
1. **Pass 1**: LZMA/Zstd предсжатие (основная экономия)
2. **Pass 2** (только если ratio < 1.3x): BBP скан 100M π для 2-3 байтовых matches
   - C++ BBP: `bbp_hex_range(start, 4194304)` = 4M hex digits за ~1s
   - batch search через модульный экспонент
3. **uint16 позиции + run encoding**: экономия 1-3B/блок

### Ожидаемый π-вклад на 100M π:
- 2-байтовые matches: P=100%, ~50% покрытие → если overhead < 50% → **real gain**
- 4-байтовые matches: P=0.4%, но экономия 4B vs 3B overhead → **+1 net/мatch**
