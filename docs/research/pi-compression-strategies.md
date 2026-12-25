#!/usr/bin/env python3
# -*- coding: utf-8 -*-
---
yaml
title: Pi-Compression-Strategies
category: mlops
trigger: Use when implementing π-search strategies for data compression, optimizing π-gain, or configuring --skip-pre toggle.
description: |
  Skill for π-based data compression using Binary PIARC format with variable-length stretch search and BBP random-access digits.
  Contains C++ π-accelerator, BBP formula implementations, and π-gain analysis.
---
# Pi-Compression-Strategies Skill

## Overview
Skill for π-based data compression using Binary PIARC format with variable-length stretch search and BBP random-access digits. Contains C++ π-accelerator, BBP formula implementations, and π-gain analysis.

## Trigger Conditions
Use when π-search compression needs to be implemented, configured, or troubleshooted. Specifically: "Use when implementing π-search strategies for data compression, optimizing π-gain, or configuring --skip-pre toggle."

## Core Behavior
Provides π-search strategies, BBP random-access digit generation, variable-length stretch detection, π-gain analysis, and PIARC v3 binary format handling. Supports both precompress-inclusive and pure π-search (--skip-pre) modes.

## Key Components

### 1. C++ BBP Fix (mod_pow_u64)
- **Problem**: Original C++ BBP code returned zeros due to `std::pow(16, n-k)` overflow for large n-k
- **Solution**: Integer modular exponentiation using `mod_pow_u64(uint64_t base, uint64_t exp, uint64_t modulus)`
- **Key fix**: `if (modulus <= 1) return 0; if (exp == 0) return 1 % modulus;`
- **Performance**: 1M π digits generation in 0.002s; digit[1M] in 1.0s

### 2. Variable-Length Stretch Search
- **Algorithm**: For each data position, find longest π-match starting there
- **min_match_hex**: Minimum match in hex characters (default=8 = 4 bytes)
- **Search strategy**: Build 4-hex → position index, then extend matches
- **Coverage**: On 1M π: P(≥2B match)=63%, P(≥4B match)=0.01%, P(≥8B match)≈0
- **On 100M π**: P(≥4B match)≈0.4%, expected ~1000 matches

### 3. π-Gain Analysis
- **Formula**: `π-gain = (bytes_reducible × 0.5) + 3b overhead`
- **1M π cache**: π-gain always > 0 (π adds bytes, not reduces)
- **100M π**: π-gain can become < 0 (π helps compression) for weakly compressible data
- **Threshold**: pre_ratio ∈ [1.1, 1.4] for π-search activation

### 4. --skip-pre Toggle
- **Purpose**: Pure π-search on raw data without LZMA/Zstd precompress
- **When to use**: Testing pure π-benefit, analyzing π contribution separately
- **Results**: 
  - low_entropy.bin: π-gain +40041b (real π contribution)
  - text_utf8.txt: π-gain +3640b (π overhead > gain on 1M π)
  - random.bin: π-gain +40b (tiny contribution)

### 5. PIARC v3 Binary Format
- **Magic**: `PIAR` (4 bytes)
- **Header**: uint16 positions + varint length + run encoding (0x80 RUN, 0x40 SINGLE)
- **Overhead**: 3B per stretch (uint16 pos + varint len)
- **Run encoding**: 0x80 = run of same digit, 0x40 = single digit

### 5. Adaptive π-Search Strategy
- **Activate when**: 1.1 ≤ pre_ratio ≤ 1.4 (weakly compressible data)
- **Disable when**: pre_ratio > 1.4 (well compressible) or pre_ratio < 1.1 (random/encrypted)
- **Fallback**: monolithic LZMA blob if π-search coverage < 15%

## Session-Specific Details (references/)
- `references/pi-gain-model.md` — Mathematical model of P(match) vs π-cache size
- `references/bbp-formula-comparison.md` — C++ BBP vs Python BBP comparison
- `references/piarc-format-v3-spec.md` — PIARC v3 binary format specification
- `scripts/test_pi_search.py` — Verification script for π-search on test files

## Pitfalls Section
- **1M π limitation**: On 1M π cache, π-search NEVER gives negative π-gain (always adds overhead). Need 100M+ π.
- **BBP overflow**: C++ BBP needs `mod_pow_u64` with `uint64_t`, NOT `std::pow` with `long double`.
- **pre_ratio thresholds**: π-search only helps on weakly compressible data (1.1 < ratio < 1.4). On random data (ratio ≈ 1.0), π only adds overhead.
- **Stretch coverage**: On 1M π, max stretch ≈ 2-3 bytes. Need 100M+ π for 4-byte+ matches.

## Skills That Use This
- `hybrid_compress.py` — main π-search pipeline
- `pi_cpp_accelerator.py` — C++ π generator + dict-index
- `piarc_format.py` — binary PIARC v3 format

## Related Skills
- `hermes-agent` — for configuring Hermes Agent itself
- `devops` — for Docker/CI pipeline integration

## Version
1.0.0 — Initial release with BBP fix, variable-length search, π-gain analysis
---