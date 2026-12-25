#!/usr/bin/env python3
"""
Простой тест поиска в π
"""

import sys
from pathlib import Path

# Добавляем путь к проекту
sys.path.append(str(Path(__file__).parent))

from src.compression.compression_core import CompressionCore

def quick_pi_test():
    """Быстрый тест поиска в π"""
    print("🧪 БЫСТРЫЙ ТЕСТ ПОИСКА В π")
    print("=" * 40)
    
    # Создаем компрессор с кешированными π
    compressor = CompressionCore(
        pi_generator=None,  # Используем кеш
        backup_enabled=True,
        adaptive_search=True,
        enable_logging=True,
        multithreaded_search=True,
        search_threads=None  # Умная система потоков
    )
    
    # Тестовые данные
    test_data = [
        ("1 байт", b"A"),
        ("2 байта", b"AB"),
        ("4 байта", b"TEST"),
        ("6 байт", b"123456"),
        ("8 байт", b"12345678"),
        ("Цифры", b"1234567890"),
    ]
    
    for name, data in test_data:
        print(f"\n🔸 Тест: {name} ({len(data)} байт)")
        
        # Сжимаем
        blocks, stats = compressor.compress_data(
            data=data,
            pi_digits="",  # Используем кеш
            block_size_range=(1, 48),
            output_file=f"test_{len(data)}bytes.txt"
        )
        
        print(f"   📊 Найдено в π: {stats.blocks_found}/{stats.blocks_total}")
        print(f"   💾 Бэкапов: {stats.backup_blocks_used}/{stats.blocks_total}")
        print(f"   📈 Коэффициент: {stats.compression_ratio:.2f}x")
        
        # Проверяем что блоки действительно найдены в π
        pi_blocks = 0
        for block in blocks:
            if block.start_pos is not None and block.end_pos is not None:
                pi_blocks += 1
        
        print(f"   🔍 Реально в π: {pi_blocks}/{stats.blocks_total}")
        
        if pi_blocks > 0:
            print(f"   ✅ НАЙДЕНО В π!")
        else:
            print(f"   💾 Использован бэкап")

if __name__ == "__main__":
    quick_pi_test()
