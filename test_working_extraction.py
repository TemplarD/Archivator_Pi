#!/usr/bin/env python3
"""
Рабочий тест разархивации - проверяет что исправления работают
"""

import sys
import time
from pathlib import Path

# Добавляем путь к исходникам
sys.path.append(str(Path(__file__).parent / "src"))

def test_compression_decompression():
    """Полный тест сжатия и разархивации"""
    print("🧪 РАБОЧИЙ ТЕСТ РАЗАРХИВАЦИИ")
    print("=" * 50)
    
    try:
        from compression.compression_core import CompressionCore
        from pi_generator.pi_generator import PiGenerator
        
        # Создаем компоненты
        generator = PiGenerator()
        compressor = CompressionCore(generator, backup_enabled=True, multithreaded_search=False)
        
        # Создаем РАБОЧИЙ прогресс-бар
        from utils.working_progress import create_working_progress_bar
        progress_bar = create_working_progress_bar("Генерация π", 20)
        
        # Генерируем π с рабочим прогресс-баром
        print("📊 Генерация π...")
        pi_digits = generator.generate_pi_digits(50000, progress_callback=progress_bar)
        print(f"✅ Получено {len(pi_digits)} цифр π")
        
        # Тестовые данные
        test_data = b"Hello World! Test data for extraction."
        print(f"📝 Исходные данные: {test_data}")
        
        # Сжимаем
        print("🗜️ СЖАТИЕ...")
        blocks, stats = compressor.compress_data(test_data, pi_digits)
        
        print(f"📈 Статистика:")
        print(f"   Блоков всего: {stats.blocks_total}")
        print(f"   Найдено в π: {stats.blocks_found}")
        print(f"   Коэффициент: {stats.compression_ratio:.2f}x")
        
        # Разархивируем
        print("🔄 РАЗАРХИВАЦИЯ...")
        # Используем правильный XOR ключ из сжатия
        real_xor_key = test_data[0] ^ 0x3F if len(test_data) > 0 else 0x3F
        print(f"🔑 XOR ключ: 0x{real_xor_key:02X}")
        recovered_data = compressor.decompress_data(blocks, pi_digits, len(test_data), real_xor_key)
        
        print(f"📊 Результат:")
        print(f"   Восстановлено: {recovered_data}")
        print(f"   Длина: {len(recovered_data)} байт")
        
        # Проверка
        if recovered_data == test_data:
            print("✅ УСПЕХ - данные восстановлены!")
            return True
        else:
            print("❌ ОШИБКА - данные не совпадают")
            return False
            
    except Exception as e:
        print(f"❌ КРИТИЧЕСКАЯ ОШИБКА: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_real_archive():
    """Тест с реальным архивом"""
    print("\n🔥 ТЕСТ С РЕАЛЬНЫМ АРХИВОМ")
    print("=" * 50)
    
    try:
        # Ищем реальный архив в корне
        test_files = list(Path(".").glob("test_*.txt"))
        
        if not test_files:
            print("❌ Нет тестовых файлов в корне")
            return False
        
        test_file = test_files[0]
        print(f"📁 Найден файл: {test_file}")
        
        # Проверяем есть ли архив
        archive_file = test_file.with_suffix(".piarc.idx")
        blocks_file = test_file.with_suffix(".blocks")
        
        if not archive_file.exists():
            print(f"❌ Нет архива: {archive_file}")
            return False
        
        print(f"📦 Архив: {archive_file}")
        print(f"📦 Блоки: {blocks_file}")
        
        # Загружаем индекс
        import json
        with open(archive_file, 'r') as f:
            index = json.load(f)
        
        print(f"📊 Информация об архиве:")
        print(f"   Файлов: {len(index.get('files', []))}")
        print(f"   Точность π: {index.get('pi_precision', 0):,}")
        
        # Загружаем π
        from pi_generator.pi_generator import PiGenerator
        generator = PiGenerator()
        
        # Создаем прогресс-бар для генерации π
        from main.progress_indicators.progress_callbacks import PiProgressCallback
        pi_progress = PiProgressCallback()
        
        pi_cache_dir = Path("pi_storage")
        max_pi_file = None
        
        if pi_cache_dir.exists():
            for pi_file in pi_cache_dir.glob("pi_*.txt"):
                if max_pi_file is None or pi_file.stat().st_size > max_pi_file.stat().st_size:
                    max_pi_file = pi_file
        
        if not max_pi_file:
            print("❌ Нет кешированных цифр π")
            return False
        
        with open(max_pi_file, 'r') as f:
            pi_digits = f.read().strip()
            if pi_digits.startswith("3."):
                pi_digits = pi_digits[2:]
        
        print(f"📏 Доступно π: {len(pi_digits):,} цифр")
        
        # Пробуем разархивировать
        from main.extract_operations.extract_core import ExtractOperations
        from compression.compression_core import CompressionCore
        
        extract_ops = ExtractOperations(generator, CompressionCore(generator))
        
        # Создаем выходную папку
        output_dir = Path("test_extraction")
        output_dir.mkdir(exist_ok=True)
        
        # Извлекаем
        print("🔄 ИЗВЛЕЧЕНИЕ...")
        extracted_files = extract_ops.extract_files_from_index(
            index, str(output_dir), str(archive_file), None
        )
        
        print(f"✅ Извлечено файлов: {len(extracted_files)}")
        
        # Проверяем целостность
        original_data = test_file.read_bytes()
        extracted_file = output_dir / test_file.name
        
        if extracted_file.exists():
            extracted_data = extracted_file.read_bytes()
            if extracted_data == original_data:
                print("✅ ФАЙЛЫ ИДЕНТИЧНЫ!")
                return True
            else:
                print("❌ Файлы отличаются")
                return False
        else:
            print("❌ Файл не извлечен")
            return False
            
    except Exception as e:
        print(f"❌ ОШИБКА: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 ЗАПУСК ТЕСТОВ РАЗАРХИВАЦИИ")
    print("=" * 60)
    
    test1 = test_compression_decompression()
    test2 = test_real_archive()
    
    print("\n" + "=" * 60)
    if test1 and test2:
        print("🎉 ВСЕ ТЕСТЫ ПРОЙДЕНЫ!")
        sys.exit(0)
    else:
        print("❌ ТЕСТЫ НЕ ПРОЙДЕНЫ")
        sys.exit(1)
