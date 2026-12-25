#!/usr/bin/env python3
"""
Тест исправленной разархивации
"""

import sys
from pathlib import Path

# Добавляем путь к исходникам
sys.path.append(str(Path(__file__).parent / "src"))

from compression.compression_core import CompressionCore
from pi_generator.pi_generator import PiGenerator

def test_extraction():
    """Тестируем сжатие и разархивацию"""
    print("🧪 Тестирование исправленной разархивации...")
    
    # Создаем генератор и ядро сжатия
    generator = PiGenerator()
    compressor = CompressionCore(generator, backup_enabled=True, multithreaded_search=False)
    
    # Генерируем π для тестов
    print("📊 Генерация π...")
    pi_digits = generator.generate_pi_digits(50000)
    print(f"✅ Сгенерировано {len(pi_digits)} цифр π")
    
    # Создаем тестовые данные
    test_data = b"Hello, World! This is a test message for Pi-Archiver Ultra compression system. " * 5
    print(f"📝 Тестовые данные: {len(test_data)} байт")
    
    # Сжимаем данные
    print("🗜️ Сжатие данных...")
    blocks, stats = compressor.compress_data(test_data, pi_digits)
    
    print(f"📈 Статистика сжатия:")
    print(f"   Исходный размер: {stats.original_size} байт")
    print(f"   Сжатый размер: {stats.compressed_size} байт")
    print(f"   Коэффициент сжатия: {stats.compression_ratio:.2f}x")
    print(f"   Найдено блоков: {stats.blocks_found}/{stats.blocks_total}")
    
    # Восстанавливаем данные
    print("🔄 Восстановление данных...")
    xor_key = 0x3F
    recovered_data = compressor.decompress_data(blocks, pi_digits, len(test_data), xor_key)
    
    print(f"📊 Результат восстановления:")
    print(f"   Восстановлено: {len(recovered_data)} байт")
    print(f"   Оригинал: {len(test_data)} байт")
    print(f"   Совпадение: {recovered_data == test_data}")
    
    if recovered_data == test_data:
        print("✅ Тест PASSED - данные восстановлены корректно!")
        return True
    else:
        print("❌ Тест FAILED - данные не совпадают")
        # Показываем различия
        for i, (a, b) in enumerate(zip(test_data, recovered_data)):
            if a != b:
                print(f"   Первое различие на позиции {i}: оригинал=0x{a:02X}, восстановлено=0x{b:02X}")
                break
        return False

def test_pi_extraction():
    """Тестируем извлечение данных из π"""
    print("\n🔍 Тестирование извлечения из π...")
    
    generator = PiGenerator()
    compressor = CompressionCore(generator, backup_enabled=True, multithreaded_search=False)
    
    # Генерируем π
    pi_digits = generator.generate_pi_digits(100000)
    
    # Создаем простые тестовые данные
    test_data = b"ABCD1234"
    print(f"📝 Тестовые данные: {test_data}")
    
    # Сжимаем
    blocks, stats = compressor.compress_data(test_data, pi_digits)
    
    # Проверяем блоки
    pi_blocks = 0
    backup_blocks = 0
    
    for block in blocks:
        if block.found_positions():
            pi_blocks += 1
            print(f"   Блок {block.block_id}: найден в π на позиции {block.start_pos}-{block.end_pos}")
        else:
            backup_blocks += 1
            print(f"   Блок {block.block_id}: использован бэкап")
    
    print(f"📊 Из π: {pi_blocks}, из бэкапов: {backup_blocks}")
    
    # Восстанавливаем
    recovered_data = compressor.decompress_data(blocks, pi_digits, len(test_data), 0x3F)
    
    print(f"🔄 Восстановлено: {recovered_data}")
    print(f"✅ Совпадение: {recovered_data == test_data}")
    
    return recovered_data == test_data

if __name__ == "__main__":
    success1 = test_extraction()
    success2 = test_pi_extraction()
    
    if success1 and success2:
        print("\n🎉 ВСЕ ТЕСТЫ ПРОЙДЕНЫ!")
        sys.exit(0)
    else:
        print("\n❌ ТЕСТЫ НЕ ПРОЙДЕНЫ")
        sys.exit(1)
