CC ?= gcc
CFLAGS ?= -O3
chud: chud.c
	$(CC) $(CFLAGS) -o chud chud.c -lgmp

chud_mt: chud_mt.c
	$(CC) $(CFLAGS) -pthread -o chud_mt chud_mt.c -lgmp -ldl

numa: chud_mt.c
	$(CC) $(CFLAGS) -DHAVE_NUMA -pthread -o chud_mt_numa chud_mt.c -lgmp -ldl -lnuma

clean:
	rm -f chud chud_mt chud_mt_numa
