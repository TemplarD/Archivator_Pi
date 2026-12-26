// Проверка: можно ли запустить gfx803-ядро через HIP-рантайм из strata (dlopen, без заголовков).
// Сборка: g++ -O2 -std=c++17 hip_dlopen_test.cpp -ldl -o hip_dlopen_test
// Запуск: LD_LIBRARY_PATH=<strata>/runtime/lib:<strata>/runtime/lib/rocm_sysdeps/lib ./hip_dlopen_test k2.hsaco
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>
#include <fstream>
#include <vector>

typedef int hipError_t;
typedef void* hipModule_t;
typedef void* hipFunction_t;
typedef void* hipStream_t;

int main(int argc, char** argv) {
    const char* lib = getenv("HIP_LIB") ? getenv("HIP_LIB") : "libamdhip64.so.7";
    void* h = dlopen(lib, RTLD_NOW | RTLD_GLOBAL);
    if (!h) { printf("dlopen fail: %s\n", dlerror()); return 1; }
    printf("dlopen %s OK\n", lib);

    auto hipInit = (hipError_t(*)(unsigned))dlsym(h, "hipInit");
    auto hipGetDeviceCount = (hipError_t(*)(int*))dlsym(h, "hipGetDeviceCount");
    auto hipGetErrorString = (const char*(*)(hipError_t))dlsym(h, "hipGetErrorString");
    printf("symbols: hipInit=%p hipGetDeviceCount=%p\n", (void*)hipInit, (void*)hipGetDeviceCount);
    if (!hipInit || !hipGetDeviceCount) return 1;

    hipError_t e = hipInit(0);
    printf("hipInit -> %d (%s)\n", e, hipGetErrorString ? hipGetErrorString(e) : "?");
    int cnt = -1;
    e = hipGetDeviceCount(&cnt);
    printf("hipGetDeviceCount -> %d, devices=%d (%s)\n", e, cnt,
           hipGetErrorString ? hipGetErrorString(e) : "?");
    if (cnt <= 0) return 1;

    // --- загрузка ядра
    const char* path = argc > 1 ? argv[1] : "k2.hsaco";
    std::ifstream f(path, std::ios::binary | std::ios::ate);
    if (!f) { printf("no file %s\n", path); return 1; }
    size_t sz = (size_t)f.tellg(); f.seekg(0);
    std::vector<char> img(sz);
    f.read(img.data(), sz);

    auto hipModuleLoadData = (hipError_t(*)(hipModule_t*, const void*))dlsym(h, "hipModuleLoadData");
    auto hipModuleGetFunction = (hipError_t(*)(hipFunction_t*, hipModule_t, const char*))dlsym(h, "hipModuleGetFunction");
    auto hipModuleLaunchKernel = (hipError_t(*)(hipFunction_t, unsigned, unsigned, unsigned,
                                                 unsigned, unsigned, unsigned, unsigned,
                                                 hipStream_t, void**, void**))dlsym(h, "hipModuleLaunchKernel");
    auto hipMalloc = (hipError_t(*)(void**, size_t))dlsym(h, "hipMalloc");
    auto hipMemcpyHtoD = (hipError_t(*)(void*, const void*, size_t, int))dlsym(h, "hipMemcpy");
    auto hipDeviceSynchronize = (hipError_t(*)())dlsym(h, "hipDeviceSynchronize");
    auto hipFree = (hipError_t(*)(void*))dlsym(h, "hipFree");
    if (!hipModuleLoadData || !hipModuleGetFunction || !hipModuleLaunchKernel) {
        printf("нет символов модуля\n"); return 1;
    }

    hipModule_t mod = nullptr;
    e = hipModuleLoadData(&mod, img.data());
    printf("hipModuleLoadData -> %d (%s)\n", e, hipGetErrorString ? hipGetErrorString(e) : "?");
    if (e != 0) return 1;

    hipFunction_t fn = nullptr;
    e = hipModuleGetFunction(&fn, mod, "k");
    printf("hipModuleGetFunction(k) -> %d (%s)\n", e, hipGetErrorString ? hipGetErrorString(e) : "?");
    if (e != 0) return 1;

    int* d = nullptr;
    e = hipMalloc((void**)&d, sizeof(int));
    printf("hipMalloc -> %d\n", e);
    int zero = 0;
    hipMemcpyHtoD(d, &zero, sizeof(int), 1 /*HostToDevice*/);

    void* args[] = { &d };
    e = hipModuleLaunchKernel(fn, 1, 1, 1, 1, 1, 1, 0, nullptr, args, nullptr);
    printf("launch -> %d (%s)\n", e, hipGetErrorString ? hipGetErrorString(e) : "?");
    e = hipDeviceSynchronize();
    printf("sync -> %d (%s)\n", e, hipGetErrorString ? hipGetErrorString(e) : "?");

    int out = -1;
    auto hipMemcpyDtoH = hipMemcpyHtoD;
    hipMemcpyDtoH(&out, d, sizeof(int), 2 /*DeviceToHost*/);
    printf("результат ядра: %d (ожидалось 42)\n", out);
    hipFree(d);
    return 0;
}
