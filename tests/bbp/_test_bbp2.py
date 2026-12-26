#!/usr/bin/env python3
import sys, time
sys.path.insert(0, "src/cpp_core/build")
import pi_core

# BBP на малых позициях, чтобы проверить корректность
t = time.time()
rng = pi_core.bbp_hex_range(0, 12)
print(f"BBP[0:12] = {rng!r} in {time.time()-t:.4f}s")
print(f"Ожидаемое: 243f6a8885a30  (hex of pi after 3.)")
print(f"Совпадение: {rng == '243f6a8885a30'}")
