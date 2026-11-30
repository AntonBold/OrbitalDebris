#!/usr/bin/env python3
"""Check the software-only centroiding (src/sw/sw_cca.c) against the golden
model the RTL is verified with (scripts/golden/cca_golden.py): same
threshold, then exact x_sum, y_sum, area per blob, in order.

    python3 scripts/sw_cca_check.py results/sw_frames.bin build/sw_cca_bench
"""

import os
import struct
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "golden"))
from cca_golden import label_objects  # noqa: E402

LIM = 64 * 10000 + 5000     # grey > 64, as src/hdl/threshold.sv


def main():
    frames, bench = sys.argv[1], sys.argv[2]
    data = open(frames, "rb").read()
    count, w, h = struct.unpack("<3I", data[4:16])

    got = {}
    out = subprocess.run([bench, frames, "1", "--dump"], check=True, capture_output=True, text=True).stdout
    for line in out.split():
        i, x, y, a = map(int, line.split(","))
        got.setdefault(i, []).append((x, y, a))

    fails = 0
    for i in range(count):
        rgb = data[16 + i * w * h * 3: 16 + (i + 1) * w * h * 3]
        img = [[2989 * rgb[p] + 5870 * rgb[p + 1] + 1140 * rgb[p + 2] >= LIM
                for p in range((y * w) * 3, ((y + 1) * w) * 3, 3)] for y in range(h)]
        want = label_objects(img)
        ok = got.get(i, []) == want
        fails += not ok
        print("%s  frame %d: %d blobs (golden %d)" % ("PASS" if ok else "FAIL", i, len(got.get(i, [])), len(want)))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
