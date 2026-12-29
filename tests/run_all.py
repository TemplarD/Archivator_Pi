#!/usr/bin/env python3
"""Общий прогон регресс-тестов Archivator_Pi.

Запуск: /home/templard/.hermes/hermes-agent/venv/bin/python3 tests/run_all.py
Сейчас включает: нишевые тесты (данные «из π»: срез, xor-срез, мозаика).
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = [
    "niche/test_niche_roundtrip.py",
    "formats/test_mul_roundtrip.py",
]


def run(rel: str) -> bool:
    path = ROOT / "tests" / rel
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    print(f"=== {rel} ===")
    try:
        spec.loader.exec_module(mod)
        mod.main()
        return True
    except SystemExit as exc:
        print(f"  (выход: {exc})")
        return exc.code in (0, None)
    except Exception as exc:                                   # noqa: BLE001
        print(f"  FAIL: {exc}")
        return False


def main():
    results = {t: run(t) for t in TESTS}
    print("\nитог:")
    for t, ok in results.items():
        print(f"  {'OK  ' if ok else 'FAIL'} {t}")
    sys.exit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    main()
