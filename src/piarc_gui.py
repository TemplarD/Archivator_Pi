#!/usr/bin/env python3
"""PIARC v6 — простой десктопный интерфейс (Tkinter, без внешних зависимостей).

Запуск:  python3 src/piarc_gui.py
Работает на системном python3 (нужен только stdlib; gmpy2 — если нет кэша π).
"""
from __future__ import annotations

import queue
import sys
import threading
import time
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from utils.piarc_v6 import encode, decode, MAGIC  # noqa: E402
from utils.piarc_v6b import MAGIC as MAGIC_B  # noqa: E402
from utils.piarc_v6c import MAGIC as MAGIC_C, peek_header  # noqa: E402
from utils.piarc_auto import (compress_best, decompress_best,  # noqa: E402
                              compress_best_with_codecs, decompress_any,
                              MAGIC_X)

PI_DIR = ROOT / "data" / "pi_storage"
_DONE = object()


def get_pi(n: int) -> str:
    p = PI_DIR / f"pi_hex_{n}.txt"
    if p.exists():
        return p.read_text().strip()[:n]
    p6 = PI_DIR / "pi_hex_1000000.txt"
    if n <= 1_000_000 and p6.exists():
        return p6.read_text().strip()[:n]
    raise FileNotFoundError(
        f"нет π-словаря {p.name}; положи файл в data/pi_storage/ "
        f"или запусти: python3 src/piarc_cli.py compress <file> --pi-len {n}")


def _varint(blob: bytes, pos: int):
    v = 0
    shift = 0
    while True:
        b = blob[pos]
        pos += 1
        v |= (b & 0x7F) << shift
        if not (b & 0x80):
            return v, pos
        shift += 7


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PIARC v6 — π-архиватор")
        self.geometry("780x520")
        self.path = tk.StringVar(value="")
        self.pi_len = tk.IntVar(value=1_000_000)
        self.min_bytes = tk.IntVar(value=3)
        self.q: queue.Queue = queue.Queue()
        self._build()

    # ------------------------------------------------------------- UI
    def _build(self):
        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")

        ttk.Label(top, text="Файл:").grid(row=0, column=0, sticky="w")
        ttk.Entry(top, textvariable=self.path, width=60).grid(row=0, column=1,
                                                             padx=6, sticky="we")
        ttk.Button(top, text="Выбрать…", command=self.browse).grid(row=0, column=2)

        opts = ttk.Frame(self, padding=(10, 0))
        opts.pack(fill="x")
        ttk.Label(opts, text="π hex-цифр:").grid(row=0, column=0, sticky="w")
        ttk.Spinbox(opts, from_=10_000, to=100_000_000, increment=100_000,
                    textvariable=self.pi_len, width=12).grid(row=0, column=1, padx=6)
        ttk.Label(opts, text="мин. длина ссылки (байт):").grid(row=0, column=2, sticky="w")
        ttk.Spinbox(opts, from_=2, to=8, textvariable=self.min_bytes,
                    width=4).grid(row=0, column=3, padx=6)

        btns = ttk.Frame(self, padding=10)
        btns.pack(fill="x")
        for text, cmd in (("Сжать (π-формат)", self.do_compress),
                          ("Лучший из всех", self.do_compress_best),
                          ("Сжать brotli", self.do_compress_brotli),
                          ("Сжать zstd", self.do_compress_zstd),
                          ("Распаковать", self.do_decompress),
                          ("Инфо", self.do_info),
                          ("GPU", self.do_gpu),
                          ("Очистить", self.clear)):
            ttk.Button(btns, text=text, command=cmd).pack(side="left", padx=4)

        self.prog = ttk.Progressbar(self, mode="indeterminate")
        self.prog.pack(fill="x", padx=10)

        self.log = tk.Text(self, height=18, wrap="word")
        self.log.pack(fill="both", expand=True, padx=10, pady=8)
        self.msg("Готово. Выбери файл и нажми «Сжать». π-словарь: "
                 f"{PI_DIR}/pi_hex_<N>.txt")
        self._drain()

    # ------------------------------------------------------------- helpers
    def msg(self, text: str):
        """Потокобезопасно: кладём в очередь, главный поток сам вставит в лог."""
        self.q.put(text)

    def _drain(self):
        try:
            while True:
                item = self.q.get_nowait()
                if item is _DONE:
                    self.prog.stop()
                    continue
                self.log.insert("end", item.rstrip() + "\n")
                self.log.see("end")
        except queue.Empty:
            pass
        self.after(100, self._drain)

    def browse(self):
        p = filedialog.askopenfilename()
        if p:
            self.path.set(p)

    def clear(self):
        self.log.delete("1.0", "end")

    def _run(self, fn):
        self.prog.start(12)
        self.update_idletasks()

        def worker():
            t0 = time.time()
            try:
                fn()
            except Exception as exc:                       # noqa: BLE001
                self.msg(f"ОШИБКА: {exc}")
            finally:
                self.msg(f"— за {time.time()-t0:.1f} с —")
                self.q.put(_DONE)

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------- actions
    def do_compress(self):
        self._compress(best=False)

    def do_compress_best(self):
        """Отдельная кнопка: сравнить наш π-формат с brotli-11/zstd-19 и взять лучший."""
        self._compress(best=True)

    def do_compress_brotli(self):
        self._classic("brotli")

    def do_compress_zstd(self):
        self._classic("zstd")

    def _classic(self, codec: str):
        """Прямое сжатие классическим кодеком (рядом с «Лучший из всех», без подмены π-формата)."""
        path = self.path.get()
        if not path or not Path(path).is_file():
            messagebox.showwarning("PIARC", "Выбери файл")
            return
        try:
            data = Path(path).read_bytes()
            if codec == "brotli":
                import brotli
                blob, ext = brotli.compress(data, quality=11), ".br"
            else:
                import zstandard as zstd
                blob, ext = zstd.ZstdCompressor(level=19).compress(data), ".zst"
        except Exception as exc:                       # noqa: BLE001
            self.msg(f"{codec}: не сжалось ({exc})")
            return
        out = Path(path + ext)
        out.write_bytes(blob)
        self.msg(f"{path} → {out}  ({codec})  orig={len(data):,}  архив={len(blob):,}  "
                 f"ratio={len(blob)/max(len(data),1):.4f}")

    def _compress(self, best: bool = False):
        path = self.path.get()
        if not path or not Path(path).is_file():
            messagebox.showwarning("PIARC", "Выбери файл")
            return

        pi_len = int(self.pi_len.get())

        def job():
            data = Path(path).read_bytes()
            pi_hex = get_pi(max(pi_len, 500_000))
            if len(pi_hex) % 2:
                pi_hex = pi_hex[:-1]
            pi_bytes = bytes.fromhex(pi_hex)
            fn = compress_best_with_codecs if best else compress_best
            blob, info = fn(data, pi_bytes, fast=len(data) > 50_000)
            out = Path(path + ".piarc")
            out.write_bytes(blob)
            back = decompress_any(blob, pi_bytes)
            self.msg(f"{path} → {out}")
            self.msg(f"  orig={len(data):,}  архив={len(blob):,}  "
                     f"π-gain={len(blob)-len(data):+,}  ratio={len(blob)/max(len(data),1):.4f}")
            self.msg(f"  конфиг: {info}")
            self.msg(f"  roundtrip: {'OK' if back == data else 'FAIL'}")

        self._run(job)

    def do_decompress(self):
        path = self.path.get()
        if not path or not Path(path).is_file():
            messagebox.showwarning("PIARC", "Выбери .piarc файл")
            return

        def job():
            blob = Path(path).read_bytes()
            pi_bytes = None
            if blob.startswith(MAGIC_X):
                out0 = Path(path[:-6] if path.endswith(".piarc") else path + ".out")
                data0 = decompress_any(blob, None)
                out0.write_bytes(data0)
                self.msg(f"{path} → {out0}  ({len(data0):,} байт, обёртка PIARX)")
                return
            if blob.startswith(MAGIC_C):
                h = peek_header(blob)
                if h["const_id"] == 0:
                    pi_bytes = bytes.fromhex(get_pi(2 * h["D"])[:2 * h["D"]])
            elif blob.startswith(MAGIC_B):
                pi_bytes = bytes.fromhex(get_pi(2 * _varint(blob, len(MAGIC_B))[0])[:2 * _varint(blob, len(MAGIC_B))[0]])
            elif not blob.startswith(MAGIC):
                raise ValueError("это не PIARC v6/v6b/v6c архив")
            data = decompress_best(blob, pi_bytes)
            out = Path(path[:-6] if path.endswith(".piarc") else path + ".out")
            out.write_bytes(data)
            self.msg(f"{path} → {out}  ({len(data):,} байт)")

        self._run(job)

    def do_info(self):
        path = self.path.get()
        if not path or not Path(path).is_file():
            messagebox.showwarning("PIARC", "Выбери .piarc файл")
            return

        def job():
            blob = Path(path).read_bytes()
            if blob.startswith(MAGIC_C):
                from utils.piarc_consts import NAMES
                h = peek_header(blob)
                cname = NAMES[h["const_id"]] if h["const_id"] < len(NAMES) else "?"
                self.msg(f"PIARC v6c: const={cname} D={h['D']:,} Б near={h['near']:,} "
                         f"ссылок={h['n_refs']:,} orig={h['orig_len']:,} "
                         f"meta={h['meta_len']:,} Б tf={h['tf_kind']}/{h['tf_param']} "
                         f"файл={len(blob):,} Б")
                orig = h["orig_len"]
            elif blob.startswith(MAGIC_B) or blob.startswith(MAGIC):
                magic = MAGIC_B if blob.startswith(MAGIC_B) else MAGIC
                p = len(magic)
                vals = []
                for _ in range(5):
                    v, p = _varint(blob, p)
                    vals.append(v)
                D, n_refs, orig, meta_len, pbits = vals
                if magic is MAGIC_B:
                    self.msg(f"PIARC v6b: D={D:,} Б, ссылок={n_refs:,}, orig={orig:,}, "
                             f"meta={meta_len:,} Б, pbits={pbits}, xor_key={blob[p]}, "
                             f"файл={len(blob):,} Б")
                else:
                    self.msg(f"PIARC v6: D={D:,} hex-цифр π, ссылок={n_refs:,}, "
                             f"orig={orig:,}, meta={meta_len:,} Б, pbits={pbits}, "
                             f"файл={len(blob):,} Б")
            else:
                raise ValueError("это не PIARC v6/v6b/v6c архив")
            self.msg(f"  π-gain={len(blob)-orig:+d} Б "
                     f"({100*(len(blob)-orig)/max(orig,1):+.2f} %)")

        self._run(job)

    def do_gpu(self):
        def job():
            from gpu_backend import gpu_info
            self.msg(gpu_info())

        self._run(job)


if __name__ == "__main__":
    App().mainloop()
