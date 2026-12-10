#!/usr/bin/env python3
"""Pull frames from a run video into a frames file for the software-only
centroiding benchmark (docs/evaluation_results.md, section 4).

    python3 scripts/sw_cca_frames.py original_data/video/SampleDataRun9.mp4 results/sw_frames.bin

Format: "SWCC", count, width, height (uint32 little-endian), then count
frames of RGB bytes. The same file goes to the laptop benchmark
(scripts/sw_cca_bench.c), MATLAB (scripts/golden/sw_cca_matlab.m) and the
board (xsdb scripts/run_board.tcl <file> loads it into DDR for
src/sw/sw_bench.c). Needs ffmpeg.
"""

import argparse
import struct
import subprocess

W, H = 1920, 1080


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("out")
    ap.add_argument("--frames", type=int, nargs="+", default=[100, 1000, 2000],
                    help="frame indices to take (default 100 1000 2000)")
    a = ap.parse_args()

    with open(a.out, "wb") as f:
        f.write(b"SWCC" + struct.pack("<3I", len(a.frames), W, H))
        for n in a.frames:
            raw = subprocess.run(
                ["ffmpeg", "-v", "error", "-i", a.video, "-vf", "select=eq(n\\,%d)" % n,
                 "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                check=True, capture_output=True).stdout
            if len(raw) != W * H * 3:
                raise SystemExit("frame %d: got %d bytes, expected %d (video must be %dx%d)"
                                 % (n, len(raw), W * H * 3, W, H))
            f.write(raw)
    print("%s: %d frames (%s), %.1f MB" % (a.out, len(a.frames), " ".join(map(str, a.frames)),
                                           (16 + len(a.frames) * W * H * 3) / 1e6))


if __name__ == "__main__":
    main()
