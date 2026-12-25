#include <Python.h>
#include <vector>
#include <string>
#include <thread>
#include <future>
#include <mutex>
#include <atomic>
#include <algorithm>
#include <chrono>
#include <iostream>

struct SearchResult {
    int task_id;
    bool found;
    int start_pos;
    int end_pos;
    double search_time;
    int thread_id;
    int attempts;
};

struct SearchTask {
    int task_id;
    std::string hex_sequence;
    std::string pi_digits;
};

class MultiThreadedPiSearcher {
private:
    int num_threads;
    std::atomic<int> completed_count{0};
    std::mutex results_mutex;
    
    SearchResult search_worker(const SearchTask& task, int thread_id) {
        auto start_time = std::chrono::high_resolution_clock::now();
        
        SearchResult result;
        result.task_id = task.task_id;
        result.found = false;
        result.start_pos = -1;
        result.end_pos = -1;
        result.thread_id = thread_id;
        result.attempts = 0;
        
        // Поиск последовательности в π
        size_t pos = task.pi_digits.find(task.hex_sequence);
        if (pos != std::string::npos) {
            result.found = true;
            result.start_pos = pos / 2;  // Конвертируем из hex позиций в байтовые
            result.end_pos = result.start_pos + task.hex_sequence.length() / 2 - 1;
        }
        
        auto end_time = std::chrono::high_resolution_clock::now();
        result.search_time = std::chrono::duration<double>(end_time - start_time).count();
        
        return result;
    }
    
public:
    MultiThreadedPiSearcher(int threads = 0) {
        if (threads <= 0) {
            num_threads = std::thread::hardware_concurrency();
            if (num_threads > 1) {
                num_threads--;  // N-1 потоков, оставляем 1 для системы
            }
        } else {
            num_threads = threads;
        }
        
        std::cout << "🔥 C++ Многопоточный поисковик: " << num_threads << " потоков из " 
                  << std::thread::hardware_concurrency() << " ядер" << std::endl;
    }
    
    std::vector<SearchResult> search_blocks_parallel(const std::vector<std::string>& blocks, 
                                                   const std::string& pi_digits) {
        std::cout << "🔥 C++ Многопоточный поиск " << blocks.size() << " блоков с " 
                  << num_threads << " потоками..." << std::endl;
        
        std::vector<SearchTask> tasks;
        tasks.reserve(blocks.size());
        
        for (size_t i = 0; i < blocks.size(); ++i) {
            // Конвертируем байты в hex строку
            std::string hex_sequence;
            for (unsigned char c : blocks[i]) {
                char hex[3];
                snprintf(hex, sizeof(hex), "%02X", c);
                hex_sequence += hex;
            }
            
            tasks.push_back({static_cast<int>(i), hex_sequence, pi_digits});
        }
        
        std::vector<std::future<std::vector<SearchResult>>> futures;
        std::vector<SearchResult> results;
        results.reserve(tasks.size());
        
        // Запускаем задачи в потоках
        for (int i = 0; i < num_threads && i < static_cast<int>(tasks.size()); ++i) {
            futures.push_back(std::async(std::launch::async, 
                [this, &tasks, i]() -> std::vector<SearchResult> {
                    std::vector<SearchResult> thread_results;
                    
                    // Распределяем задачи между потоками
                    for (size_t j = i; j < tasks.size(); j += num_threads) {
                        thread_results.push_back(search_worker(tasks[j], i));
                    }
                    
                    return thread_results;
                }));
        }
        
        // Собираем результаты
        for (auto& future : futures) {
            auto thread_results = future.get();
            results.insert(results.end(), thread_results.begin(), thread_results.end());
        }
        
        // Сортируем по task_id
        std::sort(results.begin(), results.end(), 
                  [](const SearchResult& a, const SearchResult& b) {
                      return a.task_id < b.task_id;
                  });
        
        return results;
    }
    
    int get_num_threads() const { return num_threads; }
};

// Python интерфейс
extern "C" {
    
static PyObject* py_search_blocks_parallel(PyObject* self, PyObject* args) {
    PyObject* blocks_list;
    const char* pi_digits;
    
    if (!PyArg_ParseTuple(args, "Os", &blocks_list, &pi_digits)) {
        return NULL;
    }
    
    // Конвертируем Python список в C++ вектор
    std::vector<std::string> blocks;
    Py_ssize_t num_blocks = PyList_Size(blocks_list);
    blocks.reserve(num_blocks);
    
    for (Py_ssize_t i = 0; i < num_blocks; ++i) {
        PyObject* block_obj = PyList_GetItem(blocks_list, i);
        Py_ssize_t block_size;
        char* block_data;
        PyBytes_AsStringAndSize(block_obj, &block_data, &block_size);
        if (block_data) {
            blocks.emplace_back(block_data, block_size);
        }
    }
    
    // Создаем поисковик
    static MultiThreadedPiSearcher* searcher = nullptr;
    if (!searcher) {
        searcher = new MultiThreadedPiSearcher();
    }
    
    // Выполняем поиск
    std::string pi_str(pi_digits);
    auto results = searcher->search_blocks_parallel(blocks, pi_str);
    
    // Конвертируем результаты в Python
    PyObject* results_list = PyList_New(results.size());
    for (size_t i = 0; i < results.size(); ++i) {
        const auto& result = results[i];
        
        PyObject* result_dict = PyDict_New();
        PyDict_SetItemString(result_dict, "task_id", PyLong_FromLong(result.task_id));
        PyDict_SetItemString(result_dict, "found", PyBool_FromLong(result.found));
        PyDict_SetItemString(result_dict, "start_pos", result.found ? PyLong_FromLong(result.start_pos) : Py_None);
        PyDict_SetItemString(result_dict, "end_pos", result.found ? PyLong_FromLong(result.end_pos) : Py_None);
        PyDict_SetItemString(result_dict, "search_time", PyFloat_FromDouble(result.search_time));
        PyDict_SetItemString(result_dict, "thread_id", PyLong_FromLong(result.thread_id));
        PyDict_SetItemString(result_dict, "attempts", PyLong_FromLong(result.attempts));
        
        PyList_SetItem(results_list, i, result_dict);
    }
    
    return results_list;
}

static PyMethodDef module_methods[] = {
    {"search_blocks_parallel", py_search_blocks_parallel, METH_VARARGS, 
     "C++ многопоточный поиск блоков в π"},
    {NULL, NULL, 0, NULL}
};

static struct PyModuleDef module_def = {
    PyModuleDef_HEAD_INIT,
    "multithreaded_search_cpp",
    "C++ многопоточный поисковик в π",
    -1,
    module_methods
};

PyMODINIT_FUNC PyInit_multithreaded_search_cpp(void) {
    return PyModule_Create(&module_def);
}

}
