#!/usr/bin/env python3
import sys, time
sys.path.insert(0, "src/cpp_core/build")
import pi_core

d = pi_core.bbp_hex_digit(0)
print(f"BBP digit[0] = {d!r} (expected '2')")

rng13 = pi_core.bbp_hex_range(0, 13)
print(f"BBP[0:13]  = {rng13!r}")
print(f"expected  = '243f6a8885a30'")
print(f"match: {rng13 == '243f6a8885a30'}")

# тест скорости на n=1000 (1K iterations — должно быть быстро)
t = time.time()
d1000 = pi_core.bbp_hex_digit(1000)
print(f"BBP digit[1000] = {d1000!r} in {time.time()-t:.4f}s")
