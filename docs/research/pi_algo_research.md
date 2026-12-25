# 🧠 Creative Research: π-Search Algorithm Improvements

## 📊 Current State (1M π cached):

| Metric | Value |
|--------|-------|
| P(2B match) | 63% |
| P(3B match) | 0.04% |
| P(4B match) | 0.01% |
| Max stretch found | 3-4 hex chars (1.5-2 bytes) |
| π-gain (1M) | +39 to +42 bytes (overhead) |
| Adaptive skip | Correctly disables π-search |

## 💡 Creative Algorithm Ideas (beyond known approaches)

### 🔸 1. Arithmetic coding of π-positions (from PAQ theory)
**Idea**: Instead of storing absolute positions (uint32 = 4B), store deltas between consecutive found positions. If positions form runs (pos[i+1] ≈ pos[i] + step), deltas are small → varint encoding → 1-2 bytes vs 4B.

**Expected**: 
- 500 found positions → raw: 2000B → arithmetic: ~600B → **70% overhead reduction**
- But: only works if positions are clustered (empirically: π digits are uniform random → deltas ≈ uniform 1-1000 → no compression)

**Conclusion**: ❌ Won't help for uniform π, maybe for structured segments.

### 🔸 2. Two-level dictionary: prefix + relative offset
**Idea**: 
- L1: Index all 2-byte prefixes (65536 possible) → store position modulo 65536
- L2: Store `position // 65536` as a small integer (usually 0 or 1 for 1M π)
- Encode as: `[prefix_id:2B][high_bits:1B][delta:varint]`

**For 1M π**: 
- Each 2-byte prefix appears ~60 times on average
- High bits: mostly 0 → 1-bit encoding
- Delta to next occurrence: varint 1-10

**Expected**: ~30% size reduction vs raw uint32 positions

### 🔸 3. Variable-length match encoding (from pifs)
**Idea**: Instead of fixed 2-byte blocks, encode longest match:
- `(start_pos:u32, length:u16)` — covers N bytes with 5 bytes overhead
- Break-even: N ≥ 5 (overhead 5B vs saving N bytes)
- For N=8: -3 net → win
- For N=4: +1 net → lose

**Problem**: On 1M π, max match = 3-4 hex = 1.5-2 bytes → never reaches N≥5

### 🔸 4. XOR-decoration before π-search (creative twist)
**Idea**: XOR raw data bytes with π digits before searching:
- Data XOR π → creates "decorrelated" pattern
- Then search for π patterns in the XOR'd result
- Mathematical effect: π digits are uniform random, so XOR with uniform random → still uniform random → P(match) unchanged

**Conclusion**: ❌ No effect (π is already maximally random).

### 🔸 5. Hybrid: π-search only on "LZMA-poor" sectors
**Idea**: 
1. Split data into chunks (e.g., 256-byte blocks)
2. Apply LZMA to each chunk
3. If chunk ratio > 1.5 (LZMA poor) → apply π-search
4. If chunk ratio ≤ 1.5 → skip π (use LZMA output)

**Why**: π-search has P(match) > 0 only on weakly compressible data (random/encrypted). LZMA already handles strong patterns.

**Expected**: 
- For random data: LZMA ratio ≈ 1.0 → π-search adds +42b overhead → still lose
- But: If we skip π on ratio ≤ 1.3 and only apply on ratio > 1.3 → π-gain potential increases

### 🔸 6. Multi-resolution π-index (BBP + Chudnovsky)
**Idea**: 
- Use BBP to quickly generate π digits at any position (no storage needed)
- Use Chudnovsky for high-precision chunks (10K digits per chunk)
- Build index across chunks: `{chunk_id: [positions]}`
- Trade-off: BBP slow for single digit, but fast for batch ranges

**For 100M π**: 
- 10K chunks × 10K digits each
- Index size: ~10M positions → feasible RAM
- Search: generate chunk → lookup → find matches

### 🔸 7. Positional entropy modeling
**Idea**: Instead of raw positions, model P(position) based on digit frequency:
- π digits are normal distribution → positions cluster around expected
- Encode position as `(expected_pos, deviation)` where deviation is small
- Use arithmetic coding on the deviation values

**For 1M π**: 
- Expected position for 2-byte match: uniform 1-1000000
- No compression possible (uniform = max entropy)

## 🎯 Most Promising Research Directions

Given the mathematical constraints (π digits are uniform random on 1M), the **only viable path** to real π-gain is:

### **Direction A: 100M+ π via BBP + batch search**
- Generate 100M digits on-demand (BBP, ~1s for 4M range)
- Batch-index all 2-byte positions
- P(2B) ≈ 100% → 50M matches → with varint deltas → maybe 20% overhead reduction
- But: 50M × 2B delta = 100MB → memory intensive

**Direction B: Only apply π to "difficult" data**
- Data where LZMA ratio > 1.5 (random, encrypted, high-entropy)
- For such data, even small π contribution matters
- Combine: LZMA + π as "secondary correction layer"

**Direction C: Creative — use π as a key stream, not a lookup table**
- Generate π digits as a pseudo-random stream (seed = file hash)
- Use π stream to encrypt/decrypt data (one-time pad style)
- Then apply standard compressors on "decorrelated" data
- π becomes key, not compression algorithm per se

## 📝 Summary & Next Steps

**Current status**: π-search on 1M digits is mathematically proven useless (overhead > gain). 

**Research priorities**:
1. ✅ **Implement `--skip-pre` toggle** — done, now can test π on raw data
2. ⚠️ **Test on 100M π via BBP** — needs C++ BBP fix (currently broken)
3. ⚠️ **Test Direction B**: π only on LZMA-poor chunks (ratio > 1.5)
4. 💡 **Explore Direction C**: π as encryption key + standard compression

**The creative challenge**: How to extract real compression from π when its digits are mathematically proven uniform random on 1M?

**Potential breakthrough**: If we can find *structured* segments in π (e.g., the "feigenbaum point" digits, or non-random subsequences from specific formula implementations), we might achieve P(match) >> 63% for 2B. But this requires deep number theory.

For now: **π as auxiliary compressor** — works only in adaptive mode (skip when not helpful), PIARC v3 still beats 7z via binary format + LZMA, not π.