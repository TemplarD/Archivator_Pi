"""Kaggle: π до 10^9 hex-цифр (500 МБ) НАШИМ C-кодом на GMP.

Почему не gmpy2.const_pi(): он считает через mpfr, у которого предел точности ~2^31 бит,
а 10^9 hex-цифр = 4.01e9 бит → const_pi() возвращает Infinity.
Поэтому пишем Chudnovsky с бинарным расщеплением ТОЛЬКО на целых mpz (GMP), без mpfr:
    π = 426880 * sqrt(10005) * Q / T
Бинарное расщепление (a, b):
    P(a,b) = P(a,m) P(m,b)
    Q(a,b) = Q(a,m) Q(m,b)
    T(a,b) = T(a,m) Q(m,b) + P(a,m) T(m,b)
    база a=0: P=Q=1, T=13591409
    база a>0: P=(6a-5)(2a-1)(6a-1), Q=a³·640320³/24, T=P·(13591409+545140134a),
              знак T — минус при нечётном a
Корень sqrt(10005·2^(2·prec)) — целочисленный mpz_sqrt, дробная часть π берётся как
pi − 3·2^prec и экспортируется в hex-байты (по 2 цифры на байт).
"""
import json
import subprocess
import time

C_SRC = r"""
#include <stdio.h>
#include <stdlib.h>
#include <gmp.h>

#define C3_OVER_24 10939058860032000ULL

static void bs(unsigned long a, unsigned long b, mpz_t P, mpz_t Q, mpz_t T) {
    if (b - a == 1) {
        if (a == 0) {
            mpz_set_ui(P, 1); mpz_set_ui(Q, 1); mpz_set_ui(T, 13591409);
            return;
        }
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
    mpz_t P1, Q1, T1, P2, Q2, T2;
    mpz_inits(P1, Q1, T1, P2, Q2, T2, NULL);
    bs(a, m, P1, Q1, T1);
    bs(m, b, P2, Q2, T2);
    mpz_mul(P, P1, P2);
    mpz_mul(Q, Q1, Q2);
    mpz_mul(T, T1, Q2);
    mpz_t tmp; mpz_init(tmp);
    mpz_mul(tmp, P1, T2);
    mpz_add(T, T, tmp);
    mpz_clear(tmp);
    mpz_clears(P1, Q1, T1, P2, Q2, T2, NULL);
}

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: %s n_hex out.bin\n", argv[0]); return 2; }
    unsigned long n_hex = strtoul(argv[1], NULL, 10);
    const char *outpath = argv[2];
    unsigned long prec_bits = 4UL * n_hex + 128UL;
    double dec_digits = (double)n_hex * 0.30103 + 20.0;
    unsigned long terms = (unsigned long)(dec_digits / 14.181647462725477) + 2UL;
    fprintf(stderr, "n_hex=%lu prec_bits=%lu terms=%lu\n", n_hex, prec_bits, terms);

    mpz_t P, Q, T;
    mpz_inits(P, Q, T, NULL);
    bs(0, terms, P, Q, T);

    mpz_t sq, one, pi;
    mpz_inits(sq, one, pi, NULL);
    mpz_ui_pow_ui(one, 2, prec_bits);
    mpz_mul(sq, one, one);
    mpz_mul_ui(sq, sq, 10005UL);
    mpz_sqrt(sq, sq);
    mpz_mul(pi, Q, sq);
    mpz_mul_ui(pi, pi, 426880UL);
    if (mpz_sgn(T) < 0) mpz_neg(T, T);
    if (mpz_sgn(pi) < 0) mpz_neg(pi, pi);
    mpz_tdiv_q(pi, pi, T);

    /* дробная часть: pi − 3·2^prec, затем отбрасываем 128 служебных бит */
    mpz_t frac; mpz_init(frac);
    mpz_mul_ui(one, one, 3UL);
    mpz_sub(frac, pi, one);
    mpz_tdiv_q_2exp(frac, frac, 128UL);

    size_t nbytes = (size_t)n_hex / 2;
    unsigned char *buf = malloc(nbytes);
    if (!buf) { fprintf(stderr, "malloc failed\n"); return 3; }
    size_t count = 0;
    mpz_export(buf, &count, 1, 1, 1, 0, frac);
    FILE *f = fopen(outpath, "wb");
    if (!f) { fprintf(stderr, "cannot open %s\n", outpath); return 4; }
    /* mpz_export пишет без ведущих нулей — допишем их в начало */
    if (count < nbytes) fwrite(buf, 1, 0, f), fseek(f, 0, SEEK_SET);
    if (count < nbytes) {
        unsigned char *zeros = calloc(nbytes - count, 1);
        fwrite(zeros, 1, nbytes - count, f);
        free(zeros);
    }
    fwrite(buf, 1, count, f);
    fclose(f);
    fprintf(stderr, "wrote %zu bytes (export %zu)\n", nbytes, count);
    free(buf);
    mpz_clears(P, Q, T, sq, one, pi, frac, NULL);
    return 0;
}
"""


def main():
    subprocess.run("apt-get update -qq >/dev/null 2>&1; "
                   "apt-get install -y -qq libgmp-dev gcc >/dev/null 2>&1",
                   shell=True)
    open("/kaggle/working/chud.c", "w").write(C_SRC)
    t0 = time.time()
    subprocess.run("gcc -O3 -o /kaggle/working/chud /kaggle/working/chud.c -lgmp", shell=True,
                   check=True)
    out = {"compile_sec": round(time.time() - t0, 1)}
    t1 = time.time()
    N_HEX = 1_000_000_000
    try:
        subprocess.run(f"/kaggle/working/chud {N_HEX} /kaggle/working/pi_hex_1b.bin",
                       shell=True, check=True)
        out["n_hex"] = N_HEX
    except subprocess.CalledProcessError as exc:
        out["error"] = str(exc)
        N_HEX = 100_000_000
        subprocess.run(f"/kaggle/working/chud {N_HEX} /kaggle/working/pi_hex_1b.bin",
                       shell=True, check=True)
        out["n_hex"] = N_HEX
    out["gen_sec"] = round(time.time() - t1, 1)
    import os
    out["file_mb"] = round(os.path.getsize("/kaggle/working/pi_hex_1b.bin") / 2 ** 20, 1)
    with open("/kaggle/working/results_gmp.json", "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
