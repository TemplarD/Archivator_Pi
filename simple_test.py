#!/usr/bin/env python3
"""
Простой тест сжатия и разархивации
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent / "src"))

from compression.compression_core import CompressionCore
from pi_generator.pi_generator import PiGenerator

def test():
    print("🧪 ПРОСТОЙ ТЕСТ")
    
    generator = PiGenerator()
    compressor = CompressionCore(generator)
    
    # Генерируем π
    pi_digits = generator.generate_pi_digits(50000)
    print(f"✅ π: {len(pi_digits)} цифр")
    
    # Тестовые данные
    test_data = b"Hello World!"
    print(f"📝 Данные: {test_data}")
    
    # Сжимаем
    blocks, stats = compressor.compress_data(test_data, pi_digits)
    print(f"📈 Сжатие: {stats.blocks_found}/{stats.blocks_total} блоков")
    
    # Восстанавливаем
    xor_key = test_data[0] ^ 0x3F
    recovered = compressor.decompress_data(blocks, pi_digits, len(test_data), xor_key)
    
    print(f"🔄 Восстановлено: {recovered}")
    print(f"✅ Результат: {recovered == test_data}")

if __name__ == "__main__":
    test()
