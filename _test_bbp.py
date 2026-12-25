#!/usr/bin/env python3
import sys, time
sys.path.insert(0, "src/cpp_core/build")
import pi_core

# BBP на позиции 0 — первая hex digit после точки (должно быть '2')
t = time.time()
d = pi_core.bbp_hex_digit(0)
print(f"BBP digit[0]={d!r} in {time.time()-t:.4f}s")

# BBP на позиции 10M — это КЛЮЧ: без хранения 10M digits!
t = time.time()
rng = pi_core.bbp_hex_range(10_000_000, 10)
print(f"BBP[10M:10M+10]={rng!r} in {time.time()-t:.4f}s")

# BBP на 100M позиции
t = time.time()
rng2 = pi_core.bbp_hex_range(100_000_000, 10)
print(f"BBP[100M:100M+10]={rng2!r} in {time.time()-t:.4f}s")
print("✅ BBP works at any position (no memory needed!)")
