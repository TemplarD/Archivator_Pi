// HIP-хост для find4.hsaco (gfx803). Без HIP-заголовков: dlopen libamdhip64 из strata.
// Сборка: g++ -O2 -std=c++17 hip_find4.cpp -ldl -o hip_find4
// Запуск:
//   HIP_LIB=<strata>/runtime/lib/libamdhip64.so.7 LD_LIBRARY_PATH=<strata>/runtime/lib:<...>/rocm_sysdeps/lib \
//   ./hip_find4 find4.hsaco /tmp/pi_hex.txt /tmp/needles.txt
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>
#include <fstream>
#include <string>
#include <vector>
#include <chrono>

typedef int hipError_t;
typedef void* hipModule_t;
typedef void* hipFunction_t;

static int hexval(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return 0;
}

static std::string read_text(const char* path) {
    std::ifstream f(path);
    if (!f) { fprintf(stderr, "cannot open %s\n", path); exit(1); }
    std::string s, line;
    while (std::getline(f, line)) {
        while (!line.empty() && (line.back() == '\r' || line.back() == '\n' || line.back() == ' ')) line.pop_back();
        s += line;
    }
    return s;
}

int main(int argc, char** argv) {
    const char* hsaco_path = argc > 1 ? argv[1] : "find4.hsaco";
    const char* pi_path    = argc > 2 ? argv[2] : "/tmp/pi_hex.txt";
    const char* ndl_path   = argc > 3 ? argv[3] : "/tmp/needles.txt";

    const char* lib = getenv("HIP_LIB") ? getenv("HIP_LIB") : "libamdhip64.so.7";
    void* h = dlopen(lib, RTLD_NOW | RTLD_GLOBAL);
    if (!h) { fprintf(stderr, "dlopen fail: %s\n", dlerror()); return 1; }

    auto hipInit = (hipError_t(*)(unsigned))dlsym(h, "hipInit");
    auto hipGetDeviceCount = (hipError_t(*)(int*))dlsym(h, "hipGetDeviceCount");
    auto hipGetErrorString = (const char*(*)(hipError_t))dlsym(h, "hipGetErrorString");
    auto hipMalloc = (hipError_t(*)(void**, size_t))dlsym(h, "hipMalloc");
    auto hipFree = (hipError_t(*)(void*))dlsym(h, "hipFree");
    auto hipMemcpy = (hipError_t(*)(void*, const void*, size_t, int))dlsym(h, "hipMemcpy");
    auto hipDeviceSynchronize = (hipError_t(*)())dlsym(h, "hipDeviceSynchronize");
    auto hipModuleLoadData = (hipError_t(*)(hipModule_t*, const void*))dlsym(h, "hipModuleLoadData");
    auto hipModuleGetFunction = (hipError_t(*)(hipFunction_t*, hipModule_t, const char*))dlsym(h, "hipModuleGetFunction");
    auto hipModuleLaunchKernel = (hipError_t(*)(hipFunction_t, unsigned, unsigned, unsigned,
                                                 unsigned, unsigned, unsigned, unsigned,
                                                 void*, void**, void**))dlsym(h, "hipModuleLaunchKernel");

    hipError_t e = hipInit(0);
    int cnt = 0; hipGetDeviceCount(&cnt);
    fprintf(stderr, "hipInit=%d devices=%d\n", e, cnt);
    if (cnt <= 0) return 1;

    // --- данные
    std::string pi_hex = read_text(pi_path);
    std::vector<unsigned int> pi_nib(pi_hex.size());
    for (size_t i = 0; i < pi_hex.size(); i++) pi_nib[i] = (unsigned int)hexval(pi_hex[i]);
    fprintf(stderr, "pi_hex: %zu символов\n", pi_hex.size());

    std::vector<unsigned char> mask(65536, 0);
    {
        std::ifstream f(ndl_path); std::string line; int c = 0;
        while (std::getline(f, line)) {
            while (!line.empty() && (line.back() == '\r' || line.back() == ' ')) line.pop_back();
            if (line.size() < 4) continue;
            unsigned int v = 0;
            for (int k = 0; k < 4; k++) v = (v << 4) | (unsigned int)hexval(line[k]);
            mask[v] = 1; c++;
        }
        fprintf(stderr, "needles: %d\n", c);
    }

    unsigned int max_out = 1000000, counter = 0;
    std::vector<unsigned int> hits(max_out, 0);

    // --- модуль
    std::ifstream f(hsaco_path, std::ios::binary | std::ios::ate);
    if (!f) { fprintf(stderr, "no %s\n", hsaco_path); return 1; }
    size_t sz = (size_t)f.tellg(); f.seekg(0);
    std::vector<char> img(sz); f.read(img.data(), sz);

    hipModule_t mod; e = hipModuleLoadData(&mod, img.data());
    fprintf(stderr, "hipModuleLoadData -> %d (%s)\n", e, hipGetErrorString ? hipGetErrorString(e) : "?");
    if (e != 0) return 1;

    hipFunction_t fn; e = hipModuleGetFunction(&fn, mod, "find4");
    fprintf(stderr, "hipModuleGetFunction(find4) -> %d\n", e);
    if (e != 0) return 1;

    void *d_pi = nullptr, *d_mask = nullptr, *d_hits = nullptr, *d_cnt = nullptr;
    hipMalloc(&d_pi, pi_nib.size() * 4);
    hipMalloc(&d_mask, mask.size());
    hipMalloc(&d_hits, max_out * 4);
    hipMalloc(&d_cnt, 4);
    hipMemcpy(d_pi, pi_nib.data(), pi_nib.size() * 4, 1);
    hipMemcpy(d_mask, mask.data(), mask.size(), 1);
    hipMemcpy(d_cnt, &counter, 4, 1);

    unsigned int n = (unsigned int)pi_nib.size();
    unsigned int maxo = max_out;
    void* args[] = { &d_pi, &n, &d_mask, &d_hits, &d_cnt, &maxo };

    unsigned int groups = (n + 255) / 256;
    auto t0 = std::chrono::steady_clock::now();
    e = hipModuleLaunchKernel(fn, groups, 1, 1, 256, 1, 1, 0, nullptr, args, nullptr);
    if (e != 0) { fprintf(stderr, "launch -> %d (%s)\n", e, hipGetErrorString ? hipGetErrorString(e) : "?"); return 1; }
    hipDeviceSynchronize();
    auto t1 = std::chrono::steady_clock::now();
    double sec = std::chrono::duration<double>(t1 - t0).count();

    hipMemcpy(&counter, d_cnt, 4, 2);
    printf("HIP hits: %u за %.4f с (%.1f МБ/с)\n", counter, sec, (double)n / sec / 1e6);

    if (counter) {
        hipMemcpy(hits.data(), d_hits, std::min(counter, (unsigned int)10) * 4, 2);
        for (unsigned int i = 0; i < std::min(counter, (unsigned int)10); i++) printf("  pos=%u\n", hits[i]);
    }
    hipFree(d_pi); hipFree(d_mask); hipFree(d_hits); hipFree(d_cnt);
    return 0;
}
