CC ?= gcc
CFLAGS ?= -O3
chud: chud.c
	$(CC) $(CFLAGS) -o chud chud.c -lgmp

chud_mt: chud_mt.c
	$(CC) $(CFLAGS) -pthread -o chud_mt chud_mt.c -lgmp -ldl

# NUMA-цель оставлена для истории: замер показал, что numa_alloc_local как аллокатор GMP
# катастрофически медленный (765 с против 48 с на Kaggle, Консилиум №26). NUMA-эффект
# получаем привязкой процессов через numactl (см. pool.sh / bench_numa.sh), не аллокатором.
numa: chud_mt.c
	$(CC) $(CFLAGS) -DHAVE_NUMA -pthread -o chud_mt_numa chud_mt.c -lgmp -ldl -lnuma

clean:
	rm -f chud chud_mt chud_mt_numa
