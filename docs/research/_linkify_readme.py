#!/usr/bin/env python3
"""Превращает упоминания внутренних файлов в README в markdown-ссылки.

`path/to/file` → [`path/to/file`](path/to/file) для существующих файлов/каталогов.
Уже существующие ссылки и команды (внутри backticks с пробелами) не трогаются.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"

PATH_RE = re.compile(r"`([A-Za-z0-9_][A-Za-z0-9_./\-]*(?:/|\.(?:py|md|txt|json|png|bin|spv|hip|yaml|sh|cfg))[A-Za-z0-9_./\-]*)`")


def main():
    text = README.read_text()
    changed = 0
    missing = []

    def repl(m):
        nonlocal changed
        p = m.group(1)
        target = ROOT / p.rstrip("/")
        if not target.exists():
            missing.append(p)
            return m.group(0)
        changed += 1
        return f"[`{p}`]({p})"

    out = PATH_RE.sub(repl, text)
    README.write_text(out)
    print(f"ссылок добавлено: {changed}")
    if missing:
        print("не найдены на диске (оставлены как код):", ", ".join(sorted(set(missing))))


if __name__ == "__main__":
    sys.exit(main())
