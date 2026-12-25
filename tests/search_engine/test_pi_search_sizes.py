#!/usr/bin/env python3
"""
Тест для проверки поиска блоков разных размеров в π
"""

import sys
import time
from pathlib import Path

# Добавляем путь к проекту
sys.path.append(str(Path(__file__).parent.parent))

from src.compression.compression_core import CompressionCore

def test_pi_search_different_sizes():
    """Тестируем поиск блоков разных размеров в π"""
    print("🧪 ТЕСТ ПОИСКА БЛОКОВ РАЗНЫХ РАЗМЕРОВ В π")
    print("=" * 60)
    
    # Создаем генератор π (используем C++ для теста)
    try:
        # Добавляем путь к скомпилированному модулю
        sys.path.append(str(Path(__file__).parent / "src" / "cpp_core" / "build"))
        from pi_core import PiCalculator
        pi_gen = PiCalculator()
        print("🚀 Используется C++ система генерации π")
        # Генерируем π для тестов
        print("📊 Генерация 1,000,000 цифр π...")
        pi_digits = pi_gen.compute_pi(1000000)
        print(f"📈 Получено {len(pi_digits):,} цифр π")
    except ImportError as e:
        print(f"⚠️ Ошибка импорта C++ модуля: {e}")
        from src.pi_generator.pi_generator import PiGenerator
        pi_gen = PiGenerator()
        print("⚠️ Fallback к Python системе генерации π")
        # Генерируем π для тестов
        print("📊 Генерация 1,000,000 цифр π...")
        pi_digits = pi_gen.generate_pi_digits(1000000)
        print(f"📈 Получено {len(pi_digits):,} цифр π")
    
    # Создаем компрессор с новыми параметрами
    compressor = CompressionCore(
        pi_generator=pi_gen,
        backup_enabled=True,
        adaptive_search=False,  # Отключаем адаптивный поиск для чистого теста
        enable_logging=False,  # Отключаем логирование для чистоты
        multithreaded_search=True,
        search_threads=31
    )
    
    # Тестовые данные разного размера
    test_cases = [
        {
            'name': '1 байт',
            'data': b'A',
            'expected_in_pi': 'Высокий шанс',
            'file': 'test_1byte.txt'
        },
        {
            'name': '2 байта',
            'data': b'AB',
            'expected_in_pi': 'Высокий шанс',
            'file': 'test_2bytes.txt'
        },
        {
            'name': '4 байта',
            'data': b'TEST',
            'expected_in_pi': 'Хороший шанс',
            'file': 'test_4bytes.txt'
        },
        {
            'name': '6 байт',
            'data': b'123456',
            'expected_in_pi': 'Средний шанс',
            'file': 'test_6bytes.txt'
        },
        {
            'name': '8 байт',
            'data': b'12345678',
            'expected_in_pi': 'Низкий шанс',
            'file': 'test_8bytes.txt'
        },
        {
            'name': '10 байт',
            'data': b'1234567890',
            'expected_in_pi': 'Очень низкий шанс',
            'file': 'test_10bytes.txt'
        },
        {
            'name': '12 байт',
            'data': b'1234567890AB',
            'expected_in_pi': 'Практически 0%',
            'file': 'test_12bytes.txt'
        },
        {
            name: 'Цифры "123456789"',
            data: b'1234567890' * 3,  # 30 байт
            expected_in_pi: 'Низкий шанс',
            file: 'test_digits.txt'
        },
        {
            name: 'Случайные данные',
            data: b'\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0A',
            expected_in_pi: 'Очень низкий шанс',
            file: 'test_random.txt'
        }
    ]
    
    results = []
    
    for i, test_case in enumerate(test_cases):
        print(f"\n🔸 Тест {i+1}: {test_case['name']} ({len(test_case['data'])} байт)")
        print(f"   Ожидание: {test_case['expected_in_pi']}")
        
        # Сжимаем данные с минимальным диапазоном для точного поиска
        start_time = time.time()
        blocks, stats = compressor.compress_data(
            data=test_case['data'],
            pi_digits=pi_digits,
            block_size_range=(1, len(test_case['data'])),  # Используем точный размер
            output_file=test_case['file']
        )
        compress_time = time.time() - start_time
        
        # Восстанавливаем данные
        start_time = time.time()
        recovered_data = compressor.decompress_data(
            blocks=blocks,
            pi_digits=pi_digits,
            original_size=len(test_case['data']),
            xor_key=0x3F
        )
        recover_time = time.time() - start_time
        
        # Проверяем целостность
        integrity_ok = recovered_data == test_case['data']
        
        # Анализируем результаты
        found_in_pi = stats.blocks_found
        total_blocks = stats.blocks_total
        backup_used = stats.backup_blocks_used
        
        # Проверяем что блоки действительно найдены в π
        pi_blocks = 0
        for block in blocks:
            if block.start_pos is not None and block.end_pos is not None:
                # Проверяем что позиция действительно существует в π
                start_hex = block.start_pos * 2
                end_hex = block.end_pos * 2 + 2
                if end_hex <= len(pi_digits):
                    try:
                        hex_data = pi_digits[start_hex:end_hex]
                        extracted = bytes.fromhex(hex_data)
                        if extracted == block.original_data:
                            pi_blocks += 1
                    except (ValueError, TypeError):
                        pass
        
        # Сохраняем результаты
        result = {
            'name': test_case['name'],
            'size': len(test_case['data']),
            'found_in_pi': found_in_pi,
            'total_blocks': total_blocks,
            'pi_blocks': pi_blocks,
            'backup_blocks': backup_used,
            'compression_ratio': stats.compression_ratio,
            'compress_time': compress_time,
            'recover_time': recover_time,
            'integrity': integrity_ok,
            'expected': test_case['expected_in_pi'],
            'file': test_case['file']
        }
        results.append(result)
        
        # Выводим результаты
        print(f"   📊 Результаты:")
        print(f"      Найдено в π: {found_in_pi}/{total_blocks} ({found_in_pi/total_blocks*100:.1f}%)" if total_blocks > 0 else "      Найдено в π: 0/0 (0.0%)")
        print(f"   🔍 Проверено в π: {pi_blocks}/{total_blocks} ({pi_blocks/total_blocks*100:.1f}%)" if total_blocks > 0 else "   🔍 Проверено в π: 0/0 (0.0%)")
        print(f"   💾 Бэкапов использовано: {backup_blocks}/{total_blocks} ({backup_blocks/total_blocks*100:.1f}%)" if total_blocks > 0 else "   💾 Бэкапов использовано: 0/0 (0.0%)")
        print(f"   📈 Коэффициент сжатия: {stats.compression_ratio:.2f}x")
        print(f"   ⏱️ Время сжатия: {compress_time:.3f} сек")
        print(f"   ⏱️ Время восстановления: {recover_time:.3f} сек")
        print(f"   ✅ Целостность: {'OK' if integrity_ok else 'FAILED'}")
        
        if integrity_ok:
            print(f"   📄 Файл сохранен: {test_case['file']}")
    
    # Общая статистика
    print(f"\n📊 ОБЩАЯ СТАТИСТИКА")
    print("=" * 50)
    
    total_tests = len(results)
    total_found_in_pi = sum(r['found_in_pi'] for r in results)
    total_pi_blocks = sum(r['pi_blocks'] for r in results)
    total_backup_blocks = sum(r['backup_blocks'] for r in results)
    total_blocks = sum(r['total_blocks'] for r in results)
    
    if total_blocks > 0:
        pi_success_rate = total_found_in_pi / total_blocks * 100
        pi_real_rate = total_pi_blocks / total_blocks * 100
        backup_rate = total_backup_blocks / total_blocks * 100
        
        print(f"📦 Всего тестов: {total_tests}")
        print(f"🔍 Найдено в π (из индекса): {total_found_in_pi}/{total_blocks} ({pi_success_rate:.1f}%)")
        print(f"🔍 Проверено в π (реально): {total_pi_blocks}/{total_blocks} ({pi_real_rate:.1f}%)")
        print(f"💾 Бэкапов использовано: {total_backup_blocks}/{total_blocks} ({backup_rate:.1f}%)")
        print(f"✅ Целостность всех данных: {'OK' if all(r['integrity'] for r in results) else 'FAILED'}")
    
    # Детальная статистика по размерам
    print(f"\n📈 ДЕТАЛЬНАЯ СТАТИСТИКА ПО РАЗМЕРАМ")
    print("=" * 50)
    
    for result in results:
        status = "✅" if result['integrity'] else "❌"
        pi_indicator = "🔥" if result['pi_blocks'] > 0 else "💾"
        print(f"{status} {result['name']:12} | {result['size']:4} байт | {result['pi_blocks']:2}/{result['total_blocks']:2} блоков | {pi_indicator} {result['integrity']}")
    
    return results

if __name__ == "__main__":
    test_pi_search_different_sizes()
