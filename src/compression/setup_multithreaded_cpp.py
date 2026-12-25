#!/usr/bin/env python3
"""
Setup для компиляции C++ многопоточного поисковика
"""

from setuptools import setup, Extension
from setuptools.command.build_ext import build_ext

ext_modules = [
    Extension(
        "multithreaded_search_cpp",
        sources=["multithreaded_search_cpp.cpp"],
        extra_compile_args=["-O3", "-std=c++17", "-pthread"],
        extra_link_args=["-pthread"],
        include_dirs=["/usr/include/pybind11"],
    ),
]

setup(
    name="multithreaded_search_cpp",
    ext_modules=ext_modules,
    cmdclass={"build_ext": build_ext},
    zip_safe=False,
)
