// HIP-ядро поиска 4-hex «needle» в π для gfx803 (Fury X).
// Компилируется БЕЗ hip-заголовков: -nogpuinc -nogpulib + __attribute__((global))
// Сборка:
//   amdclang++ -x hip --offload-arch=gfx803 --cuda-device-only -nogpuinc -nogpulib -c find4.hip -o find4.o
//   clang-offload-bundler --unbundle --type=o --targets=hipv4-amdgcn-amd-amdhsa--gfx803 \
//       --input=find4.o --output=find4.hsaco
// Запуск: hip_find4 (dlopen libamdhip64 из strata)

extern "C" __attribute__((global)) void find4(
    const unsigned int* pi,      // nibble-значения hex-цифр π (0..15)
    unsigned int n,              // число цифр
    const unsigned char* mask,   // 65536 флагов нужных 4-граммов
    unsigned int* hits,          // выходные позиции
    unsigned int* counter,       // счётчик попаданий
    unsigned int max_out)
{
    unsigned int i = __builtin_amdgcn_workgroup_id_x() * 256u
                   + __builtin_amdgcn_workitem_id_x();
    if (i + 4u > n) return;

    unsigned int v = (pi[i] << 12) | (pi[i + 1u] << 8) |
                     (pi[i + 2u] << 4) | pi[i + 3u];
    if (mask[v] != 0u) {
        unsigned int slot = __atomic_fetch_add(counter, 1u, __ATOMIC_RELAXED);
        if (slot < max_out) hits[slot] = i;
    }
}
