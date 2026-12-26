#!/usr/bin/env python3
"""Создаёт тестовые файлы для сравнения архиваторов"""
import os

files = {
    "text_repeated.txt": b"\xd0\x9b\xd1\x83\xd0\xbd\xd0\xbd\xd0\xb0\xd1\x8f \xd0\xbd\xd0\xbe\xd1\x87\xd1\x8c, \xd0\xb8 \xd1\x86\xd1\x8b\xd0\xbf\xd0\xbb\xd1\x91\xd0\xbd\xd0\xbe\xd0\xba\n" * 200,
    "low_entropy.bin": bytes(range(256)) * 400,
    "random.bin": os.urandom(8000),
    "long_repeat.bin": b"\xAA\xBB\xCC\xDD" * 5000,
    "text_utf8.txt": ("Hello World " * 600 + "\u0410\u0440\xd1\x85\xd0\xb8\xd0\xb2\xd0\xb0\: " * 600).encode("utf-8")[:12000],
}
os.makedirs("test_compare", exist_ok=True)
for name, data in files.items():
    with open(f"test_compare/{name}", "wb") as f:
        f.write(data)
    print(f"{name}: {len(data)} байт")
print("total:", sum(len(d) for d in files.values()), "байт")
