#!/usr/bin/env python3
"""Верификация README: все упомянутые файлы существуют, цифры совпадают с замером."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"
PY = sys.executable

text = README.read_text()

# 1) все пути из README (в обратных кавычках и в ссылках [..](..))
paths = set()
for m in re.finditer(r"`([A-Za-z0-9_./\-]+\.(?:py|md|txt|bin|json|png|comp|spv|hip))`", text):
    paths.add(m.group(1))
for m in re.finditer(r"\]\(([^)]+)\)", text):
    p = m.group(1)
    if not p.startswith("http"):
        paths.add(p.rstrip("/"))

missing = []
for p in sorted(paths):
    cand = ROOT / p
    if p.endswith("/"):
        cand = ROOT / p.rstrip("/")
    if not cand.exists():
        missing.append(p)
print(f"путей в README: {len(paths)}, отсутствуют: {len(missing)}")
for m in missing:
    print("   НЕТ:", m)

# 2) таблица результатов: прогоняем compress_best на каждом файле и сверяем
sys.path.insert(0, str(ROOT / "src"))
from utils.piarc_auto import compress_best, decompress_best  # noqa: E402

pi_hex = (ROOT / "data/pi_storage/pi_hex_100000000.txt").read_text().strip()
pi_bytes = bytes.fromhex(pi_hex[:1_000_000])

expected = {}
for m in re.finditer(
        r"(?:\[`test_compare/([a-z_0-9.]+)`\]\(test_compare/[^)]+\)|`test_compare/([a-z_0-9.]+)`)"
        r"\s*\|\s*([\d\s]+)\|\s*\*\*([\d\s]+)\*\*", text):
    name = m.group(1) or m.group(2)
    expected[name] = int(m.group(4).replace(" ", "").replace("\u202f", ""))

print(f"\nфайлов в таблице README: {len(expected)}")
ok = True
for f, exp in expected.items():
    data = (ROOT / "test_compare" / f).read_bytes()
    blob, info = compress_best(data, pi_bytes, fast=len(data) > 50_000)
    match = decompress_best(blob, pi_bytes) == data
    flag = "OK " if (len(blob) == exp and match) else "!! "
    if len(blob) != exp or not match:
        ok = False
    print(f"  {flag}{f:20s} README={exp:6d} факт={len(blob):6d} roundtrip={match} {info}")

print("\nИТОГ:", "README соответствует замерам" if ok and not missing else "ЕСТЬ РАСХОЖДЕНИЯ")
