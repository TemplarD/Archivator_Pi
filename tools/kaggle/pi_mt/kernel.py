"""Kaggle: 100M hex-цифр pi многопоточным chud_mt (pthreads + проба GPU/NUMA)."""
import json, os, subprocess, time

C_SRC = r"""/* chud_mt.c — многопоточный генератор hex-цифр π (Chudnovsky + бинарное расщепление).
 *
 * Модульность:
 *   - потоки: блок [0, terms) режется на T частей, каждая считается своим pthread
 *     (GMP внутри однопоточный, поэтому параллелим независимые поддеревья расщепления);
 *   - NUMA: при сборке с -DHAVE_NUMA (-lnuma) GMP-аллокатор переводится на
 *     numa_alloc_local, а потоки раскладываются по узлам (numa_run_on_node);
 *   - GPU: проба Vulkan/CUDA через dlopen (без линковки) — печатает, что доступно.
 *     Выгрузка больших умножений на GPU пока не реализована (см. ROADMAP, Консилиум №24).
 *
 * Сборка:  make            (однопоточный chud + chud_mt)
 *          make numa       (chud_mt с NUMA)
 * Запуск:  ./chud_mt <n_hex> <out.bin> [threads] [probe-gpu]
 */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <pthread.h>
#include <dlfcn.h>
#include <gmp.h>

#ifdef HAVE_NUMA
#include <numa.h>
#include <numaif.h>
#endif

#define C3_OVER_24 10939058860032000ULL

static void bs(unsigned long a, unsigned long b, mpz_t P, mpz_t Q, mpz_t T) {
    if (b - a == 1) {
        if (a == 0) { mpz_set_ui(P, 1); mpz_set_ui(Q, 1); mpz_set_ui(T, 13591409); return; }
        mpz_set_ui(P, 6*a - 5);
        mpz_mul_ui(P, P, 2*a - 1);
        mpz_mul_ui(P, P, 6*a - 1);
        mpz_set_ui(Q, a);
        mpz_mul_ui(Q, Q, a);
        mpz_mul_ui(Q, Q, a);
        mpz_mul_ui(Q, Q, C3_OVER_24);
        mpz_t lin;
        mpz_init(lin);
        mpz_set_ui(lin, 545140134UL);
        mpz_mul_ui(lin, lin, a);
        mpz_add_ui(lin, lin, 13591409UL);
        mpz_mul(T, P, lin);
        mpz_clear(lin);
        if (a & 1UL) mpz_neg(T, T);
        return;
    }
    unsigned long m = a + (b - a) / 2;
    mpz_t P1, Q1, T1, P2, Q2, T2, tmp;
    mpz_inits(P1, Q1, T1, P2, Q2, T2, tmp, NULL);
    bs(a, m, P1, Q1, T1);
    bs(m, b, P2, Q2, T2);
    mpz_mul(P, P1, P2);
    mpz_mul(Q, Q1, Q2);
    mpz_mul(T, T1, Q2);
    mpz_mul(tmp, P1, T2);
    mpz_add(T, T, tmp);
    mpz_clears(P1, Q1, T1, P2, Q2, T2, tmp, NULL);
}

typedef struct {
    unsigned long a, b;
    int node;
    mpz_t P, Q, T;
} Task;

static void *worker(void *arg) {
    Task *t = (Task *)arg;
#ifdef HAVE_NUMA
    if (t->node >= 0 && numa_available() >= 0) numa_run_on_node(t->node);
#endif
    bs(t->a, t->b, t->P, t->Q, t->T);
    return NULL;
}

/* ---------------------------------------------------------------- NUMA + GMP */
#ifdef HAVE_NUMA
static int g_numa_on = 0;
static void *nu_alloc(size_t n) {
    if (!g_numa_on) return malloc(n);
    void *p = numa_alloc_local(n);
    return p ? p : malloc(n);
}
static void *nu_realloc(void *ptr, size_t old, size_t n) {
    if (!g_numa_on) return realloc(ptr, n);
    void *p = numa_alloc_local(n);
    if (p && ptr) { size_t c = old < n ? old : n; memcpy(p, ptr, c); numa_free(ptr, old); }
    return p;
}
static void nu_free(void *ptr, size_t n) {
    if (!g_numa_on) { free(ptr); return; }
    numa_free(ptr, n ? n : 1);
}
#endif

/* ---------------------------------------------------------------- GPU-проба (dlopen) */
static int probe_gpu(void) {
    int found = 0;
    void *vk = dlopen("libvulkan.so.1", RTLD_NOW);
    if (vk) { printf("GPU: Vulkan libvulkan.so.1 найдена\n"); found = 1; }
    else printf("GPU: Vulkan недоступен\n");
    void *cu = dlopen("libcuda.so.1", RTLD_NOW);
    if (cu) { printf("GPU: CUDA libcuda.so.1 найдена\n"); found = 1; }
    else printf("GPU: CUDA недоступен\n");
    if (found) printf("GPU: выгрузка больших умножений пока не реализована (см. ROADMAP)\n");
    return found;
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: %s n_hex out.bin [threads] [probe-gpu]\n", argv[0]);
        return 2;
    }
    unsigned long n_hex = strtoul(argv[1], NULL, 10);
    const char *outpath = argv[2];
    int nthreads = (argc > 3) ? atoi(argv[3]) : (int)sysconf(_SC_NPROCESSORS_ONLN);
    if (nthreads < 1) nthreads = 1;
    if (argc > 4 && strcmp(argv[4], "probe-gpu") == 0) probe_gpu();

#ifdef HAVE_NUMA
    if (numa_available() >= 0) {
        g_numa_on = 1;
        mp_set_memory_functions(nu_alloc, nu_realloc, nu_free);
        printf("NUMA: узлов %d, аллокатор GMP переведён на numa_alloc_local\n",
               numa_num_configured_nodes());
    } else printf("NUMA: недоступно\n");
#else
    printf("NUMA: сборка без libnuma (make numa)\n");
#endif

    unsigned long prec_bits = 4UL * n_hex + 128UL;
    double dec_digits = (double)n_hex * 0.30103 + 20.0;
    unsigned long terms = (unsigned long)(dec_digits / 14.181647462725477) + 2UL;
    if ((unsigned long)nthreads > terms) nthreads = (int)terms;
    printf("n_hex=%lu prec_bits=%lu terms=%lu threads=%d\n",
           n_hex, prec_bits, terms, nthreads);
    fflush(stdout);

    Task *tasks = calloc(nthreads, sizeof(Task));
    pthread_t *th = calloc(nthreads, sizeof(pthread_t));
    int nodes = 1;
#ifdef HAVE_NUMA
    if (g_numa_on) nodes = numa_num_configured_nodes();
#endif
    unsigned long step = terms / (unsigned long)nthreads;
    for (int i = 0; i < nthreads; i++) {
        tasks[i].a = (unsigned long)i * step;
        tasks[i].b = (i == nthreads - 1) ? terms : (unsigned long)(i + 1) * step;
        tasks[i].node = (nodes > 1) ? (i % nodes) : -1;
        mpz_inits(tasks[i].P, tasks[i].Q, tasks[i].T, NULL);
        pthread_create(&th[i], NULL, worker, &tasks[i]);
    }
    for (int i = 0; i < nthreads; i++) pthread_join(th[i], NULL);

    /* последовательная склейка: T = T_prev*Q_i + P_prev*T_i, P = P_prev*P_i, Q = Q_prev*Q_i */
    mpz_t P, Q, T, tmp;
    mpz_inits(P, Q, T, tmp, NULL);
    mpz_set(P, tasks[0].P); mpz_set(Q, tasks[0].Q); mpz_set(T, tasks[0].T);
    for (int i = 1; i < nthreads; i++) {
        mpz_mul(tmp, P, tasks[i].T);
        mpz_mul(T, T, tasks[i].Q);
        mpz_add(T, T, tmp);
        mpz_mul(P, P, tasks[i].P);
        mpz_mul(Q, Q, tasks[i].Q);
    }
    for (int i = 0; i < nthreads; i++) mpz_clears(tasks[i].P, tasks[i].Q, tasks[i].T, NULL);

    mpz_t sq, one, pi, frac;
    mpz_inits(sq, one, pi, frac, NULL);
    mpz_ui_pow_ui(one, 2, prec_bits);
    mpz_mul(sq, one, one);
    mpz_mul_ui(sq, sq, 10005UL);
    mpz_sqrt(sq, sq);
    mpz_mul(pi, Q, sq);
    mpz_mul_ui(pi, pi, 426880UL);
    if (mpz_sgn(T) < 0) mpz_neg(T, T);
    if (mpz_sgn(pi) < 0) mpz_neg(pi, pi);
    mpz_tdiv_q(pi, pi, T);
    mpz_mul_ui(one, one, 3UL);
    mpz_sub(frac, pi, one);
    mpz_tdiv_q_2exp(frac, frac, 128UL);

    size_t nbytes = (size_t)n_hex / 2;
    unsigned char *buf = malloc(nbytes ? nbytes : 1);
    if (!buf) { fprintf(stderr, "malloc failed\n"); return 3; }
    size_t count = 0;
    mpz_export(buf, &count, 1, 1, 1, 0, frac);
    FILE *f = fopen(outpath, "wb");
    if (!f) { fprintf(stderr, "cannot open %s\n", outpath); return 4; }
    if (count < nbytes) {
        unsigned char *zeros = calloc(nbytes - count, 1);
        fwrite(zeros, 1, nbytes - count, f);
        free(zeros);
    }
    fwrite(buf, 1, count, f);
    fclose(f);
    fprintf(stderr, "wrote %zu bytes (export %zu)\n", nbytes, count);
    free(buf);
    free(tasks);
    free(th);
    mpz_clears(P, Q, T, tmp, sq, one, pi, frac, NULL);
    return 0;
}
"""


def main():
    subprocess.run("apt-get update -qq >/dev/null 2>&1; apt-get install -y -qq libgmp-dev libnuma-dev gcc >/dev/null 2>&1", shell=True)
    open("/kaggle/working/chud_mt.c", "w").write(C_SRC)
    out = {}
    out["compile_mt"] = subprocess.run("gcc -O3 -pthread -o /kaggle/working/chud_mt /kaggle/working/chud_mt.c -lgmp -ldl", shell=True).returncode
    out["compile_numa"] = subprocess.run("gcc -O3 -DHAVE_NUMA -pthread -o /kaggle/working/chud_mt_numa /kaggle/working/chud_mt.c -lgmp -ldl -lnuma", shell=True).returncode
    out["cpus"] = os.cpu_count()
    N = 100_000_000
    for name, binpath, threads in (("1_thread", "/kaggle/working/chud_mt", 1),
                                   ("all_threads", "/kaggle/working/chud_mt", os.cpu_count()),
                                   ("numa_all", "/kaggle/working/chud_mt_numa", os.cpu_count())):
        if not os.path.exists(binpath):
            out[name] = "binary missing"
            continue
        t0 = time.time()
        r = subprocess.run(f"{binpath} {N} /kaggle/working/pi_{name}.bin {threads} probe-gpu", shell=True, capture_output=True, text=True)
        out[name] = {"sec": round(time.time() - t0, 1), "threads": threads, "log": r.stdout[-400:] + r.stderr[-300:]}
        print(name, out[name]["sec"])
    with open("/kaggle/working/results_mt.json", "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
