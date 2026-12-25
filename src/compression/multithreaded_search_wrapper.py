#!/usr/bin/env python3
"""
Python обертка для C++ многопоточного поисковика
"""

import sys
import os
from pathlib import Path

# Добавляем путь к C++ модулю
current_dir = Path(__file__).parent
sys.path.insert(0, str(current_dir))

try:
    import multithreaded_search_cpp
    CPP_AVAILABLE = True
    print("✅ C++ многопоточный поисковик загружен")
except ImportError as e:
    CPP_AVAILABLE = False
    print(f"❌ C++ многопоточный поисковик недоступен: {e}")

class CppMultiThreadedSearcher:
    """C++ многопоточный поисковик с максимальной производительностью"""
    
    def __init__(self, num_threads: int = None):
        if not CPP_AVAILABLE:
            raise ImportError("C++ многопоточный поисковик недоступен")
        
        self.num_threads = num_threads
        print(f"🔥 C++ Многопоточный поисковик инициализирован")
    
    def search_blocks_parallel(self, blocks, pi_digits, progress_callback=None):
        """
        C++ многопоточный поиск блоков в π с максимальной загрузкой CPU
        
        Args:
            blocks: список байтовых блоков
            pi_digits: строка с цифрами π
            progress_callback: функция прогресса (опционально)
            
        Returns:
            список результатов поиска
        """
        print(f"🔥 C++ Многопоточный поиск {len(blocks)} блоков...")
        
        # Вызываем C++ функцию
        results = multithreaded_search_cpp.search_blocks_parallel(blocks, pi_digits)
        
        # Конвертируем результаты в формат Python
        from dataclasses import dataclass
        from typing import List, Optional
        
        @dataclass
        class SearchResult:
            task_id: int
            found: bool
            start_pos: Optional[int]
            end_pos: Optional[int]
            search_time: float
            thread_id: int
            attempts: int
        
        python_results = []
        for result in results:
            python_results.append(SearchResult(
                task_id=result['task_id'],
                found=result['found'],
                start_pos=result['start_pos'] if result['start_pos'] is not None else None,
                end_pos=result['end_pos'] if result['end_pos'] is not None else None,
                search_time=result['search_time'],
                thread_id=result['thread_id'],
                attempts=result['attempts']
            ))
        
        print(f"✅ C++ поиск завершен: {len(python_results)} результатов")
        return python_results

def create_cpp_multithreaded_searcher(num_threads: int = None):
    """Создает C++ многопоточный поисковик"""
    if CPP_AVAILABLE:
        return CppMultiThreadedSearcher(num_threads)
    else:
        return None
