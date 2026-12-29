#!/usr/bin/env bash
# Замер NUMA: один процесс на узле 0 (эталон) против двух независимых процессов
# одновременно (по одному на каждый из 2 NUMA-узлов).
set -u
cd "$(dirname "$0")"
N=${1:-100000000}

echo "--- ${N} hex, один процесс на узле 0 ---"
/usr/bin/time -f "%e с" numactl --cpunodebind=0 --membind=0 ./chud "$N" /tmp/n0.bin

echo "--- два независимых ${N} ОДНОВРЕМЕННО (узел 0 + узел 1) ---"
s=$(date +%s.%N)
numactl --cpunodebind=0 --membind=0 ./chud "$N" /tmp/c0.bin 2>/dev/null &
p1=$!
numactl --cpunodebind=1 --membind=1 ./chud "$N" /tmp/c1.bin 2>/dev/null &
p2=$!
wait "$p1" "$p2"
e=$(date +%s.%N)
echo "wall: $(echo "$e - $s" | bc) с (два задания)"

cmp /tmp/c0.bin /tmp/n0.bin && cmp /tmp/c1.bin /tmp/n0.bin && echo "оба вывода идентичны эталону"
