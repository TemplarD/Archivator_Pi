#!/usr/bin/env python3
"""Multi-threaded π-search using 39 threads + C++ accelerator."""

import sys
import multiprocessing as mp
import time
import os

sys.path.insert(0, 'src/cpp_core/build')

from pi_cpp_accelerator import CPPAccelerator
from hermes_tools import read_file


def search_single_file(args):
    """Search π stretches for one file - runs in worker process."""
    filepath, use_precompress = args
    
    # Initialize C++ π accelerator (fast 1M digits gen)
    acc = CPPAccelerator()
    
    # Read test file
    result = read_file(filepath)
    if not result:
        return {'stretches': 0, 'hex_reducible': 0, 'file': filepath}
    
    data = result['content'].encode('utf-8') if isinstance(result['content'], str) else result['content']
    
    # Variable-length π-search
    # Using C++ accelerator for π generation + dict-index lookup
    from src.hybrid_compress import detect_stretches
    stretches = detect_stretches(acc, data, use_precompress=use_precompress)
    
    hex_reducible = sum(s['hex_match'] for s in stretches)
    
    return {
        'stretches': len(stretches),
        'hex_reducible': hex_reducible,
        'file': os.path.basename(filepath)
    }


def multi_threaded_pi_search(filepaths, num_threads=39, use_precompress=False):
    """
    Distribute π-search across num_threads threads.
    Uses C++ accelerator for fast π generation.
    """
    # Prepare arguments for each thread
    args = [(fp, use_precompress) for fp in filepaths]
    
    # Run in parallel with specified threads
    with mp.Pool(processes=num_threads) as pool:
        results = pool.map(search_single_file, args, chunksize=1)
    
    # Aggregate results
    total_stretches = sum(r['stretches'] for r in results)
    total_hex_reducible = sum(r['hex_reducible'] for r in results)
    
    return {
        'total_stretches': total_stretches,
        'total_hex_reducible': total_hex_reducible,
        'files_processed': len(results),
        'threads_used': num_threads,
        'per_file': {r['file']: {'stretches': r['stretches'], 'hex_reducible': r['hex_reducible']} for r in results}
    }


if __name__ == '__main__':
    # Test files
    test_files = [
        'test_compare/text_repeated.txt',
        'test_compare/low_entropy.bin', 
        'test_compare/random.bin',
        'test_compare/long_repeat.bin',
        'test_compare/text_utf8.txt'
    ]
    
    print(f"Multi-threaded π-search: {39} threads")
    print(f"Files: {test_files}")
    print()
    
    # Test without precompress (pure π-search)
    print("=" * 60)
    print("TEST: Pure π-search (--skip-pre mode)")
    print("=" * 60)
    start = time.time()
    result = multi_threaded_pi_search(test_files, num_threads=39, use_precompress=False)
    elapsed = time.time() - start
    
    print(f"\nResults in {elapsed:.2f}s:")
    print(f"  Total stretches: {result['total_stretches']}")
    print(f"  Total hex reducible: {result['total_hex_reducible']} hex ({result['total_hex_reducible'] * 0.5:.0f} bytes)")
    print(f"  Files processed: {result['files_processed']}")
    print(f"  Threads used: {result['threads_used']}")
    
    for fname, data in result['per_file'].items():
        print(f"  {fname}: {data['stretches']} stretches, {data['hex_reducible']} hex reducible")
    
    # Test with precompress (adaptive mode)
    print()
    print("=" * 60)
    print("TEST: Adaptive mode (π-search enabled if pre_ratio appropriate)")
    print("=" * 60)
    start = time.time()
    result2 = multi_threaded_pi_search(test_files, num_threads=39, use_precompress=True)
    elapsed = time.time() - start
    
    print(f"\nResults in {elapsed:.2f}s:")
    print(f"  Total stretches: {result2['total_stretches']}")
    print(f"  Total hex reducible: {result2['total_hex_reducible']} hex")
    print(f"  Files processed: {result2['files_processed']}")
    
    for fname, data in result2['per_file'].items():
        print(f"  {fname}: {data['stretches']} stretches, {data['hex_reducible']} hex reducible")