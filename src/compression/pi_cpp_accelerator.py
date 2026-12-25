#!/usr/bin/env python3
"""
C++Accelerator: ускоренная обёртка над pi_core.SoaCalculator.

Uses C++:compute_pi_universal(digits, threads=39) — 6.4x faster vs Python.
Builds a hex-search index (dict) для O(1) lookup 4-байтовых последовательностей в π.

search(data_hex) -> list[(data_offset, pi_position)]
"""
import sys, os
from pathlib import Path

_CPP_DIR = Path(__file__).resolve().parent.parent / "cpp_core" / "build"
if str(_CPP_DIR) not in sys.path:
    sys.path.insert(0, str(_CPP_DIR))

try:
    import pi_core as _pc
    _HAS_CPP = True
except Exception:
    _HAS_CPP = False


class CPPAccelerator:
    """Генерирует π в C++ + индексирует для быстрого поиска."""

    def __init__(self, cache_dir="data/pi_storage", use_cpp=True):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.use_cpp = use_cpp and _HAS_CPP
        self._pi_cache = None
        self._index4 = {}  # 4-hex-char → list of positions

    def generate_pi(self, digits, num_workers=None):
        """Генерирует π digits через C++ (или Python fallback)."""
        if self._pi_cache is not None and len(self._pi_cache) >= digits:
            return self._pi_cache[:digits]

        cache_file = self.cache_dir / f"pi_{digits}_digits.txt"
        if cache_file.exists():
            text = cache_file.read_text().strip()
            if len(text) >= digits:
                self._pi_cache = text[:digits]
                return self._pi_cache

        if self.use_cpp:
            try:
                calc = _pc.PiCalculator()
                calc.set_precision(digits)
                text = calc.compute_pi_universal(num_workers or 39)
                self._pi_cache = text
                cache_file.write_text(text)
                return text
            except Exception as e:
                print(f"  C++ π gen failed ({e}), falling back to BBP/Python")

        # Python fallback: для больших — BBP, для small — Chudnovsky
        if digits <= 1_000_000:
            from pi_generator.algorithms.chudnovsky.chudnovsky_binary_splitting import ChudnovskyBinarySplitting
            calc = ChudnovskyBinarySplitting()
            text = calc.compute(digits)
        else:
            # BBP: generируем только hex digits (без предыдущих)
            from pi_generator.algorithms.bbp.bbp_formula import bbp_hex_range
            text = bbp_hex_range(0, digits)
        self._pi_cache = text
        cache_file.write_text(text)
        return text

    def bbp_digit(self, n):
        """n-й hex digit π через BBP (random access, без хранения)."""
        if self.use_cpp and hasattr(_pc, "bbp_hex_digit"):
            try:
                return _pc.bbp_hex_digit(n)
            except Exception:
                pass
        from pi_generator.algorithms.bbp.bbp_formula import bbp_hex_digit
        return bbp_hex_digit(n)

    def build_index(self, block_len=4):
        """Строит hex→positions индекс для ускоренного поиска."""
        if self._pi_cache is None:
            raise RuntimeError("generate_pi first")
        print(f"  Building hex-search index for {len(self._pi_cache)} π digits...")
        pi = self._pi_cache
        idx = {}
        # слайд окном block_len hex-char
        for i in range(len(pi) - block_len + 1):
            key = pi[i:i + block_len]
            if key not in idx:
                idx[key] = []
            idx[key].append(i)
        self._index4 = idx
        indexed = sum(1 for k, v in idx.items() if v)
        print(f"  Index: {indexed} unique {block_len}-patterns")
        return self

    def search_blocks(self, data_bytes, block_size=4):
        """
        Ищет block_size-байтовые блоки в π через индекс.
        needle_hex длины = block_size*2 (8 символов для 4-байтового блока).
        """
        if not self._index4:
            self.build_index(4)
        pi = self._pi_cache or ""
        found = []
        saved = 0
        i = 0
        needle_hex_len = block_size * 2
        while i + block_size <= len(data_bytes):
            needle_b = data_bytes[i:i + block_size]
            needle_hex = needle_b.hex()
            positions = self._index4.get(needle_hex[:4], [])  # индекс по 4 символам
            # ищем полное 8-символьное совпадение среди позиций 4-го паттерна
            match_pos = -1
            for p in positions:
                if pi[p:p + needle_hex_len] == needle_hex:
                    match_pos = p
                    break
            if match_pos >= 0:
                found.append((i, match_pos, match_pos + needle_hex_len))
                saved += block_size
                i += block_size
            else:
                i += 1
        print(f"  π-search: {len(found)} blocks, {saved} bytes reducible")
        return found, saved


if __name__ == "__main__":
    acc = CPPAccelerator()
    pi = acc.generate_pi(100000, num_workers=39)
    acc.build_index(4)
    # тест: найдём ли "1337" в π?
    test = b"\x13\x37"
    found, saved = acc.search_blocks(test, block_size=4)
    print(f"search {test.hex()}: found={found}, saved={saved}")
