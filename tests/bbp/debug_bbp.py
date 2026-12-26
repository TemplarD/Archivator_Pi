#!/usr/bin/env python3
"""Debug C++ BBP vs Python BBP"""

import sys
sys.path.insert(0, 'src/cpp_core/build')

try:
    import pi_core
    print("C++ BBP digit[0]:", pi_core.bbp_hex_digit(0))
    print("C++ BBP range[0:13]:", pi_core.bbp_hex_range(0, 13))
except Exception as e:
    print(f"C++ BBP error: {e}")

# Python reference
from src.pi_generator.algorithms.bbp.bbp_formula import bbp_hex_digit, bbp_hex_range
print("Python BBP digit[0]:", bbp_hex_digit(0))
print("Python BBP range[0:13]:", bbp_hex_range(0, 13))