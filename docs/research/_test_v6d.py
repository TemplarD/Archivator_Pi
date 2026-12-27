#!/usr/bin/env python3
"""v6d против v6c на лучших конфигах: размер и roundtrip."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from utils import piarc_v6c as v6c, piarc_v6d as v6d, v6c_fast as F  # noqa: E402
from utils.piarc_consts import NAMES, get_constant  # noqa: E402

CFG = {
    "long_repeat.bin": ("2pi", 250_000, 250_000, "add", 45),
    "text_utf8.txt": ("ln2", 250_000, 31_250, "xor", 60),
    "text_repeated.txt": ("pi", 125_000, 15_625, "add", 162),
    "low_entropy.bin": ("sqrt2", 250_000, 250_000, "add", 8),
}


def main():
    pi_all = bytes.fromhex((ROOT / "data/pi_storage/pi_hex_100000000.txt")
                           .read_text().strip())[:500_000]
    print(f"{'файл':20s} {'orig':>7s} {'v6c':>7s} {'v6d':>7s} {'Δ':>7s} "
          f"{'%':>7s} {'uniq':>5s} {'v6c rt':>7s} {'v6d rt':>7s}")
    for f, (cname, D, near, kind, prm) in CFG.items():
        data = (ROOT / "test_compare" / f).read_bytes()
        buf = pi_all[:D] if cname == "pi" else get_constant(cname, D)[:D]
        idx = F.build_index(buf)
        d = v6c.transform(data, v6c.TF_KINDS[kind], prm)
        refs = F.find_refs_np(d, buf, idx, near)
        ci = NAMES.index(cname)
        b_c = v6c.encode_refs(d, [buf], refs, near=near,
                              tf_kind=v6c.TF_KINDS[kind], tf_param=prm, const_id=ci)
        b_d = v6d.encode_refs(d, [buf], refs, near=near,
                              tf_kind=v6c.TF_KINDS[kind], tf_param=prm, const_id=ci)
        ok_c = v6c.decode(b_c, [buf]) == data
        ok_d = v6d.decode(b_d, [buf]) == data
        h = v6d.peek_header(b_d)
        print(f"{f:20s} {len(data):7d} {len(b_c):7d} {len(b_d):7d} "
              f"{len(b_d)-len(b_c):+7d} {100*(len(data)-len(b_d))/len(data):+7.2f} "
              f"{h['n_uniq']:5d} {str(ok_c):>7s} {str(ok_d):>7s}")


if __name__ == "__main__":
    main()
