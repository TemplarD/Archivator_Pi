#!/usr/bin/env bash
# pool.sh — пул независимых генераций π^hex по NUMA-узлам.
# Привязка каждого процесса — к узлу с наибольшей свободной памятью (numactl --hardware),
# с учётом резерва под задачу. Параллелится то, что реально масштабируется: независимые задачи
# (см. Консилиум №25: 2× работы за 1.07× времени на 2 NUMA-узлах).
#
# usage: bash pool.sh <n_hex> <count> [outdir] [reserve_mb]
set -u
cd "$(dirname "$0")"

N=${1:-10000000}
CNT=${2:-2}
OUT=${3:-/tmp}
RESERVE=${4:-4096}

[ -x ./chud ] || make -s chud

# --- свободная память по узлам
declare -A FREE
while read -r k1 k2 k3 val rest; do
    if [ "$k1" = "node" ] && [ "$k3" = "free:" ]; then
        FREE[$k2]=$(( val - RESERVE ))
    fi
done < <(numactl --hardware 2>/dev/null)

nodes=($(printf '%s\n' "${!FREE[@]}" | sort -n))
if [ ${#nodes[@]} -eq 0 ]; then
    nodes=(0); FREE[0]=999999
fi
echo "узлы: ${nodes[*]}  свободно(МБ, с резервом ${RESERVE}): $(for n in "${nodes[@]}"; do printf 'node%s=%s ' "$n" "${FREE[$n]}"; done)"

start=$(date +%s.%N)
pids=()
for i in $(seq 1 "$CNT"); do
    # выбираем узел с максимумом свободной памяти, где ещё есть место под задачу
    best=""
    for n in "${nodes[@]}"; do
        if [ "${FREE[$n]}" -ge 1024 ]; then
            [ -z "$best" ] && best=$n
            [ "${FREE[$n]}" -gt "${FREE[$best]}" ] && best=$n
        fi
    done
    if [ -z "$best" ]; then
        best=${nodes[0]}
        echo "  (памяти на узлах мало — задача $i всё равно запускается на узле $best)"
    fi
    # оценка памяти задачи: ~1 КБ на 1 hex-цифру пиковых (P/Q/T) → N/1024 МБ × 3
    need=$(( (N / 1024 / 1024) * 3 + 512 ))
    FREE[$best]=$(( FREE[$best] - need ))
    out="${OUT}/pi_pool_${i}_${N}.bin"
    echo "  задача $i → узел $best → $out"
    NUMACTL="numactl --cpunodebind=${best} --membind=${best}"
    if ! $NUMACTL true 2>/dev/null; then NUMACTL=""; fi
    ( $NUMACTL ./chud "$N" "$out" 2>/dev/null ) &
    pids+=($!)
done
fail=0
for p in "${pids[@]}"; do wait "$p" || fail=1; done
end=$(date +%s.%N)
wall=$(echo "$end - $start" | bc)
echo "готово: ${CNT} задач по ${N} hex за ${wall} с (fail=${fail})"
if [ "$fail" = "0" ] && [ "$CNT" -gt 1 ]; then
    ok=1
    for i in $(seq 2 "$CNT"); do
        cmp -s "${OUT}/pi_pool_1_${N}.bin" "${OUT}/pi_pool_${i}_${N}.bin" || ok=0
    done
    [ "$ok" = "1" ] && echo "все выводы идентичны" || echo "ВНИМАНИЕ: выводы различаются"
fi
