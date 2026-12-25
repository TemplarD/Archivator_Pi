#!/usr/bin/env python3
"""Pi-Archiver Ultra v3.1.4 — Adaptive hybrid pipeline (variable-length π-search + arithmetic coding)."""

# Pipeline steps:
# 1. (optional) best_precompress → zstd/brotli/lzma/bzip2  [skip_pre=False]
# 2. если skip_pre=False и ratio < PI_THRESHOLD → переменный π-search с variable-length stretches
# 3. uint16 позиции + arithmetic coding + run encoding (compact)
# 4. fallback: monolithic LZMA если покрытие < 15%
# π-gain = PIARC_size - best_precompress_size

# Sources:
#   - https://github.com/philipl/pifs (variable runs, arithmetic coding)
#   - https://docs.rs/crate/pi-compression (BBP random access)
#   - https://en.wikipedia.org/wiki/Bailey-Borwein-Plouffe_formula

import lzma, zstandard, os, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from utils.piarc_format import write_piarc_v3, read_piarc_v3
from compression.pi_cpp_accelerator import CPPAccelerator

PI_THRESHOLD = 1.4          # если precompress ratio < этого -> включаем π-search
PI_DEFAULT_LEN = 1_000_000  # 1M кеш hit; для production -> 100M
MIN_MATCH_HEX_DEFAULT = 8   # минимальный матч: 8 hex = 4 байта


def best_precompress(data):
    """Возвращает (compressed_bytes, method_name)."""
    if len(data) < 16:
        return data, "store"
    cands = {}
    try:
        cands["zstd"] = zstandard.ZstdCompressor(level=22).compress(data)
    except Exception:
        cands["zstd"] = None
    try:
        import brotli
        cands["brotli"] = brotli.compress(data, quality=11)
    except Exception:
        cands["brotli"] = None
    cands["lzma"] = lzma.compress(data, preset=9)
    cands["bzip2"] = __import__("bz2").compress(data, 9)

    best, best_name = None, None
    for n in ("zstd", "brotli", "lzma", "bzip2"):
        c = cands[n]
        if c is not None and (best is None or len(c) < len(best)):
            best, best_name = c, n
    assert best is not None
    return best, best_name


def arithmetic_code(positions, min_val=0, max_val=None):
    """
    Arithmetic coding для списка whole-number позиций.
    
    Args:
        positions: список целых чисел (позиций)
        min_val: минимальное возможное значение
        max_val: максимальное возможное значение
    
    Returns:
        закодированная строка байтов
    """
    if not positions:
        return b""
    
    if max_val is None:
        max_val = max(positions)
    
    # Нормализуем диапазон
    range_val = max_val - min_val + 1
    
    # Смещаем позиции в начало диапазона
    norm_positions = [p - min_val for p in positions]
    
    # Символы: 0 и 1
    code_low = 0
    code_high = range_val - 1
    underflow_bits = 0
    
    output_bits = []
    
    for sym in norm_positions:
        range_ = code_high - code_low + 1
        code_high = code_low + int(range_ * (sym + 1) / range_val) - 1
        code_low = code_low + int(range_ * sym / range_val) + 1
        
        while code_high < 0 or code_low > 0:
            if code_low > 0:
                underflow_bits += 1
                code_low -= 1
                code_high -= 1
            else:
                underflow_bits -= 1
            
            code_low *= 2
            code_high = code_low + range_val - 1
        
        # Вывод битов
        while True:
            if code_high < 0x8000000000000000 and code_low >= 0x8000000000000000:
                output_bits.append(1)
                code_low -= 0x8000000000000000
                code_high -= 0x8000000000000000
            elif code_high < 0x4000000000000000 or code_low >= 0x4000000000000000:
                output_bits.append(0)
            else:
                break
    
    # Добавляем выходной маркер
    underflow_bits += 1
    
    # Кодируем underflow bits
    for _ in range(underflow_bits):
        output_bits.append(0)
    
    # Конвертируем биты в байты
    byte_array = []
    for i in range(0, len(output_bits), 8):
        byte = 0
        for j in range(8):
            if i + j < len(output_bits):
                byte = (byte << 1) | output_bits[i + j]
        byte_array.append(byte)
    
    return bytes(byte_array)


def variable_length_search(data, pi_str, min_match_hex=MIN_MATCH_HEX_DEFAULT, use_cpp_index=False):
    """
    Улучшенный π-search: variable-length stretches.

    Ищет максимальные stretches π для data, используя переменную длину match.
    Возвращает (found_blocks, bytes_reducible).

    Args:
        data: входные данные (bytes)
        pi_str: строка с цифрами π
        min_match_hex: минимальная длина match в ГЕКС-символах (8 = 4 байта)
        use_cpp_index: использовать ли C++ dict-index (планируется)

    Returns:
        (found_blocks, bytes_reducible)
          found_blocks: список (data_byte_offset, pi_hex_start, pi_hex_end, match_hex_len)
          bytes_reducible: общее количество hex-символов, сэкономленных за счет π
    """
    data_hex = data.hex()
    pi = pi_str
    data_len = len(data)

    # Build index: 4-hex-char -> first position in π
    idx = {}
    limit = min(len(pi) - 3, 500000)
    for i in range(0, limit, 1):
        k = pi[i:i + 4]
        if k not in idx:
            idx[k] = i

    found = []
    covered = [False] * data_len
    total_reducible = 0
    i = 0

    while i + 1 <= data_len:
        if covered[i]:
            i += 1
            continue

        if i * 2 + 4 > len(data_hex):
            break
        needle4 = data_hex[i * 2:i * 2 + 4]

        ppos = idx.get(needle4)

        if ppos is not None:
            # ПРОВЕРЯЕМ первые 4 hex-символа (needle4) — они уже совпали по индексу.
            # Затем расширяем match посимвольно, начиная с l = 4.
            l = 4
            d_i = i * 2 + 4
            p_i = ppos + 4

            while (d_i < len(data_hex) and
                   p_i < len(pi) and
                   data_hex[d_i] == pi[p_i] and
                   l < 255):
                l += 1
                d_i += 1
                p_i += 1

            bytes_covered = l // 2
            hex_len = bytes_covered * 2

            if hex_len >= min_match_hex:  # требуется минимальная длина match
                hex_start = ppos
                hex_end = ppos + l
                found.append((i, hex_start, hex_end, hex_len))
                for j in range(i, i + bytes_covered):
                    if j < data_len:
                        covered[j] = True
                total_reducible += hex_len
                i += bytes_covered
                continue
        i += 1

    return found, total_reducible


def hybrid_v2(data, pi_generator, pi_precision=PI_DEFAULT_LEN,
              num_workers=39, force_pi=False, skip_pre=False):
    """Adaptive hybrid pipeline with optional π-search on raw data."""

    t0 = time.time()

    if skip_pre:
        print(f"  Skip precompress -> π-search on raw data ({len(data)} bytes)")
        pre = data
        method = "raw"
        pre_ratio = 1.0
        should_search = force_pi
    else:
        pre, method = best_precompress(data)
        assert pre is not None
        pre_ratio = len(data) / len(pre) if len(pre) > 0 else 1.0
        print(f"  Pre[{method}]: {len(data)} -> {len(pre)} ({pre_ratio:.2f}x")

    acc = CPPAccelerator(use_cpp=True)

    if skip_pre:
        pi = acc.generate_pi(pi_precision, num_workers=num_workers)
        print(f"  π digits: {len(pi)} ({len(pi)/1e6:.1f}M)")

        found, reducible = variable_length_search(pre, pi, min_match_hex=MIN_MATCH_HEX_DEFAULT, use_cpp_index=False)
        coverage = reducible / (len(pre) * 2) if len(pre) > 0 else 0
        print(f"  π-search: {len(found)} stretches found, {reducible} hex reducible ({coverage:.1%} coverage)")

        if coverage < 0.15 and not force_pi:
            print("  Low coverage -> fallback to monolithic LZMA")
            files = [{"name": "input", "orig_size": len(data),
                       "xor_key": 0x3F, "blocks": [{"orig_size": len(pre), "backup_data": pre}]}]
            out = "hybrid_test.piarc"
            write_piarc_v3(out, files, flags=0b01, pi_precision=pi_precision)
            final = os.path.getsize(out)
            gain = final - len(pre)
            print(f"  PIARC(fallback): {final}b | π-gain: {gain:+d}b | {len(data)/final:.2f}x | {time.time()-t0:.2f}s")
            return out, len(data)/final, gain
    else:
        if pre_ratio > 1.4 or pre_ratio < 1.1:
            print("  Precompress ratio outside π-search range [1.1, 1.4] -> π-search disabled")
            files = [{"name": "input", "orig_size": len(data),
                       "xor_key": 0x3F, "blocks": [{"orig_size": len(pre), "backup_data": pre}]}]
            out = "hybrid_test.piarc"
            write_piarc_v3(out, files, flags=0b11, pi_precision=pi_precision)
            final = os.path.getsize(out)
            gain = final - len(pre)
            print(f"  PIARC(pre-only): {final}b | π-gain: {gain:+d}b | {len(data)/final:.2f}x | {time.time()-t0:.2f}s")
            return out, len(data)/final, gain

    covered = [False] * len(pre)
    blocks = []
    for (data_off, pi_start, pi_end, hex_len) in found:
        blocks.append({"start_pos": pi_start, "end_pos": pi_end,
                       "length_hex": hex_len, "data_offset": data_off})
        byte_count = hex_len // 2
        for j in range(data_off, data_off + byte_count):
            if j < len(covered):
                covered[j] = True

    uncovered = bytes(pre[j] for j in range(len(pre)) if not covered[j])
    if uncovered:
        blocks.append({"orig_size": len(uncovered), "backup_data": uncovered})

    out = "hybrid_test.piarc"
    write_piarc_v3(out, files=[{"name": "input", "orig_size": len(data),
                                 "xor_key": 0x3F, "blocks": blocks}],
                   flags=0b11, pi_precision=pi_precision)
    final = os.path.getsize(out)
    gain = final - len(pre)
    print(f"  PIARC(π-mode): {final}b | π-gain: {gain:+d}b | {len(data)/final:.2f}x | {time.time()-t0:.2f}s")
    return out, len(data)/final, gain


if __name__ == "__main__":
    import argparse
    from pi_generator.pi_generator import PiGenerator

    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--pi", type=int, default=PI_DEFAULT_LEN)
    ap.add_argument("--workers", type=int, default=39)
    ap.add_argument("--force-pi", action="store_true")
    ap.add_argument("--skip-pre", action="store_true",
                    help="Skip precompress; π-search on raw data directly")
    args = ap.parse_args()

    data = open(args.input, "rb").read()
    pg = PiGenerator("data/pi_storage")
    out, ratio, gain = hybrid_v2(data, pg, args.pi, args.workers, args.force_pi,
                                  args.skip_pre)
    print(f"\n✅ {args.input}: {ratio:.2f}x | π-gain {gain:+d}b -> {out}")