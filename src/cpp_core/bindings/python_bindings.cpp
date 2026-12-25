#include <cmath>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include <thread>
#include "chudnovsky_calculator.h"

namespace py = pybind11;
using namespace pybind11::literals;

// BBP term: coeff * 1/(8k+d)
struct BbpTerm { long double coeff; int d_off; };
static const BbpTerm BBP_TERMS[4] = {{4.0L, 1}, {-2.0L, 4}, {-1.0L, 5}, {-1.0L, 6}};

static uint64_t mod_pow_u64(uint64_t base, uint64_t exp, uint64_t modulus) {
    if (modulus <= 1) return 0;
    uint64_t result = 1 % modulus;
    base %= modulus;
    while (exp > 0) {
        if (exp & 1) result = (result * base) % modulus;
        exp >>= 1;
        base = (base * base) % modulus;
    }
    return result;
}

// Simple test function
static int test_mod_pow() {
    // Test cases
    if (mod_pow_u64(16, 0, 1) != 0) return -1;  // 1 % 1 = 0
    if (mod_pow_u64(16, 0, 5) != 1) return -2;  // 1 % 5 = 1
    if (mod_pow_u64(16, 1, 5) != 1) return -3;  // 16 % 5 = 1
    if (mod_pow_u64(16, 2, 5) != 1) return -4;  // 256 % 5 = 1
    return 0;
}

static long double bbp_digit_frac(uint64_t n) {
    long double total = 0.0L;
    for (const auto& t : BBP_TERMS) {
        long double s = 0.0L;
        // Part 1
        for (uint64_t k = 0; k <= n; k++) {
            uint64_t denom = 8 * k + t.d_off;
            uint64_t pow_mod = mod_pow_u64(16, n - k, denom);
            s += (long double)pow_mod / (long double)denom;
        }
        // Part 2
        for (uint64_t k = n + 1; k <= n + 60; k++) {
            uint64_t denom = 8 * k + t.d_off;
            int exp = (int)(n - k);  // negative
            long double p = std::pow(16.0L, (long double)exp);
            s += p / (long double)denom;
        }
        total += t.coeff * s;
    }
    total = std::fmod(total, 1.0L);
    if (total < 0) total += 1.0L;
    return total;
}

// Debug version: returns the raw total before fmod
static long double bbp_digit_frac_debug(uint64_t n, int term_idx) {
    const auto& t = BBP_TERMS[term_idx];
    long double s = 0.0L;
    // Part 1: k=0..n
    for (uint64_t k = 0; k <= n; k++) {
        uint64_t denom = 8 * k + t.d_off;
        uint64_t pow_mod = mod_pow_u64(16, n - k, denom);
        s += (long double)pow_mod / (long double)denom;
    }
    // Part 2: k=n+1..n+60
    long double s2 = 0.0L;
    for (uint64_t k = n + 1; k <= n + 60; k++) {
        uint64_t denom = 8 * k + t.d_off;
        int exp = (int)(n - k);  // negative
        long double p = std::pow(16.0L, (long double)exp);
        s2 += p / (long double)denom;
    }
    return t.coeff * (s + s2);
}

// Debug: just part 2
static long double bbp_debug_part2(uint64_t n, int term_idx) {
    const auto& t = BBP_TERMS[term_idx];
    long double s2 = 0.0L;
    for (uint64_t k = n + 1; k <= n + 60; k++) {
        uint64_t denom = 8 * k + t.d_off;
        int exp = (int)(n - k);  // negative
        long double p = std::pow(16.0L, (long double)exp);
        s2 += p / (long double)denom;
    }
    return t.coeff * s2;
}

PYBIND11_MODULE(pi_core, m) {
    m.doc() = "Pi Archiver Core - высокопроизводительные вычисления π";
    
    py::class_<pi_archiver::ChudnovskyCalculator>(m, "PiCalculator")
        .def(py::init<int>(), py::arg("precision") = 100000)
        .def("compute_pi", &pi_archiver::ChudnovskyCalculator::compute_pi, 
             py::arg("num_threads") = 0,
             "Вычислить π с указанным количеством потоков")
        .def("compute_pi_optimized", &pi_archiver::ChudnovskyCalculator::compute_pi_optimized,
             py::arg("num_threads") = 0,
             "Вычислить π с оптимизацией")
        .def("compute_pi_universal", &pi_archiver::ChudnovskyCalculator::compute_pi_universal,
             py::arg("num_threads") = 0,
             "Вычислить π с универсальной оптимизацией")
        .def("compute_pi_adaptive", &pi_archiver::ChudnovskyCalculator::compute_pi_adaptive,
             py::arg("num_threads") = 0,
             "Вычислить π с адаптивной системой потоков")
        .def("set_precision", &pi_archiver::ChudnovskyCalculator::set_precision,
             py::arg("precision"),
             "Установить точность вычислений")
        .def("get_precision", &pi_archiver::ChudnovskyCalculator::get_precision,
             "Получить текущую точность")
        .def_static("get_optimal_threads", 
                   &pi_archiver::ChudnovskyCalculator::get_optimal_threads,
                   "Получить оптимальное количество потоков для системы");
    
    // Утилиты
    m.def("get_system_info", []() {
        return py::dict(
            "hardware_threads"_a = std::thread::hardware_concurrency(),
            "optimal_threads"_a = pi_archiver::ChudnovskyCalculator::get_optimal_threads()
        );
    }, "Получить информацию о системе");

    // BBP: вычисление n-го hex digit π (без предыдущих)
    // https://en.wikipedia.org/wiki/Bailey%E2%80%93Borwein%E2%80%93Plouffe_formula
    // Формула: digit = frac(16 * [4*S1 - 2*S4 - S5 - S6])
    // где S_d(n) = sum_{k=0}^{n} 16^(n-k) mod (8k+d) / (8k+d)   [integer]
    //          + sum_{k=n+1}^{n+60} 16^(n-k) / (8k+d)            [дробная, сходится]
    m.def("bbp_hex_digit", [](uint64_t n) -> char {
        long double total = bbp_digit_frac(n);
        int hexval = (int)(total * 16.0L) % 16;
        const char* hexd = "0123456789abcdef";
        return hexd[hexval];
    }, py::arg("n"), "BBP: n-й hex digit π без хранения");

    // BBP batch
    m.def("bbp_hex_range", [](uint64_t start, int count) -> std::string {
        std::string result;
        result.reserve(count);
        for (int i = 0; i < count; i++) {
            long double total = bbp_digit_frac(start + i);
            int hexval = (int)(total * 16.0L) % 16;
            const char* hexd = "0123456789abcdef";
            result += hexd[hexval];
        }
        return result;
    }, py::arg("start"), py::arg("count"), "BBP: count hex digits π с позиции start");

    // Debug: raw term contribution
    m.def("bbp_debug_term", [](uint64_t n, int term_idx) -> long double {
        return bbp_digit_frac_debug(n, term_idx);
    }, py::arg("n"), py::arg("term_idx"), "BBP debug: raw term contribution");

    m.def("bbp_digit_frac", [](uint64_t n) -> long double {
        return bbp_digit_frac(n);
    }, py::arg("n"), "BBP: raw fraction");

    m.def("bbp_debug_part2", [](uint64_t n, int term_idx) -> long double {
        return bbp_debug_part2(n, term_idx);
    }, py::arg("n"), py::arg("term_idx"), "BBP debug: just part 2");

    m.def("test_mod_pow", []() -> int {
        return test_mod_pow();
    }, "Test mod_pow_u64 function");

    m.attr("__version__") = "1.1.0-bbp";
}
