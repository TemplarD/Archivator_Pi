#!/usr/bin/env python3
"""Отладка roundtrip v6d: где расходится."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d, v6c_fast as F  # noqa: E402
from utils.piarc_consts import NAMES, get_constant  # noqa: E402

CFG = {
    "text_utf8.txt": ("ln2", 250_000, 31_250, "xor", 60),
    "text_repeated.txt": ("pi", 125_000, 15_625, "add", 162),
}


def main():
    pi_all = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                           .read_text().strip())[:500_000]
    for f, (cname, D, near, kind, prm) in CFG.items():
        data = (ROOT / "test_compare" / f).read_bytes()
        buf = pi_all[:D] if cname == "pi" else get_constant(cname, D)[:D]
        idx = F.build_index(buf)
        d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
        refs = F.find_refs_np(d, buf, idx, near)
        blob = v6d.encode_refs(d, [buf], refs, near=near, tf_kind=v6c.TF_KINDS[kind],
                               tf_param=prm, const_id=NAMES.index(cname))
        h = v6d.peek_header(blob)
        print(f"{f}: bd={len(blob)} hdr={h}")
        try:
            back = v6d.decode(blob, [buf])
        except Exception as exc:                                  # noqa: BLE001
            print("   decode error:", exc)
            continue
        print(f"   len(back)={len(back)} len(d)={len(d)} equal={back == d}")
        if back != d:
            for i in range(min(len(back), len(d))):
                if back[i] != d[i]:
                    print(f"   первое расхождение на {i}: back={back[i]:02x} d={d[i]:02x}")
                    print(f"   back[{max(0,i-8)}:{i+8}]={back[max(0,i-8):i+8].hex()}")
                    print(f"   d   [{max(0,i-8)}:{i+8}]={d[max(0,i-8):i+8].hex()}")
                    break
        # сверим метаданные: первые пары
        print("   первые refs:", refs[:4])


if __name__ == "__main__":
    main()
