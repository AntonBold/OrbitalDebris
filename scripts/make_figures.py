#!/usr/bin/env python3
"""Poster figures from the evaluation results (docs/evaluation_results.md).

    python3 scripts/make_figures.py            # writes results/figures/*.png
    python3 scripts/make_figures.py --poster   # bigger text, results/figures/poster/

Reads results/test_runs/run7.log (PS timing, frame drops, A53 software
benchmark) and the Vivado reports (results/reports/utilization_hier.txt,
results/reports/power.txt).
Accuracy numbers come from scripts/classify_check.py on run7 (8 min to
re-run) and are written below. The annotated video still is made with
scripts/render_run.py, and the matching input frame with ffmpeg. Needs matplotlib (pip install matplotlib) and ffmpeg.

PNG at 300 dpi on white, sized for a PowerPoint poster.
"""

import os
import sys
import re
import subprocess
import tempfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
RUNS = os.path.join(RES, "test_runs")
REPORTS = os.path.join(RES, "reports")
OUT = os.path.join(RES, "figures")
POSTER = False
POSTER_SHRINK = 1.4         # --poster: canvas this much smaller, so text is this much larger relative to it
BUDGET_MS = 1000 / 30

# reference categorical palette, light mode, slots 1-3 (all-pairs safe)
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
GREY, LIGHT_GREY = "#9c9c9c", "#d9d9d9"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.size": 15, "axes.titlesize": 18, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.titlepad": 14, "axes.labelsize": 15, "axes.labelcolor": TEXT2, "axes.edgecolor": GREY,
    "axes.spines.top": False, "axes.spines.right": False, "xtick.color": TEXT2, "ytick.color": TEXT,
    "text.color": TEXT, "legend.frameon": False, "legend.fontsize": 14, "figure.dpi": 100,
    "savefig.dpi": 300, "savefig.bbox": "tight", "savefig.facecolor": "white",
})


def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path)
    plt.close(fig)
    print("wrote", os.path.relpath(path, ROOT))


def grid(ax, axis="x"):
    ax.grid(axis=axis, color=GRID, linewidth=1)
    ax.set_axisbelow(True)


def budget_line(ax, vertical=True, label=True):
    (ax.axvline if vertical else ax.axhline)(BUDGET_MS, color=TEXT, linestyle="--", linewidth=1.5)
    if label:
        if vertical:
            ax.text(BUDGET_MS, 1.0, " 33.3 ms frame budget (30 fps)", transform=ax.get_xaxis_transform(),
                    va="bottom", ha="center", fontsize=13, color=TEXT)
        else:
            ax.text(1.0, BUDGET_MS, " 33.3 ms budget", transform=ax.get_yaxis_transform(),
                    va="center", ha="left", fontsize=13, color=TEXT)


# ---------------------------------------------------------------- data

def read_log():
    timing, frames, sw = [], [], None
    for line in open(os.path.join(RUNS, "run7.log"), errors="replace"):
        m = re.match(r"frame (\d+):", line)
        if m:
            frames.append(int(m.group(1)))
        elif line.startswith("| timing"):
            stages = dict((k, [int(v) / 1000 for v in vals.split("/")])
                          for k, vals in re.findall(r"(\w+) (\d+/\d+/\d+)", line))
            timing.append(stages)
        elif "sw_bench: us min/mean/max" in line:
            sw = dict((k, int(vals.split("/")[1]) / 1000) for k, vals in re.findall(r"(\w+) (\d+/\d+/\d+)", line))
    return timing, frames, sw


def hier_row(name):
    """LUTs, FFs, RAMB36, RAMB18, DSP of an instance in utilization_hier.txt."""
    for line in open(os.path.join(REPORTS, "utilization_hier.txt")):
        cells = [c.strip() for c in line.split("|")]
        if len(cells) > 11 and cells[1] == name:
            return dict(lut=int(cells[3]), ff=int(cells[7]), b36=float(cells[8]), b18=float(cells[9]),
                        dsp=int(cells[11]))
    raise SystemExit("no %s in utilization_hier.txt" % name)


def power_rows():
    p = {}
    for line in open(os.path.join(REPORTS, "power.txt")):
        cells = [c.strip() for c in line.split("|")]
        if len(cells) > 2:
            try:
                p.setdefault(cells[1], float(cells[2]))
            except ValueError:
                pass
    return p


# ---------------------------------------------------------------- figures

def fig_budget(sw):
    """Frame budget left for classification + tracking, software vs FPGA centroiding."""
    cent = sw["total"]
    if POSTER:      # compact: short labels, large text, nothing past the plot on the right
        rows = [("ARM software", cent), ("FPGA (ours)", 0.0)]
        fs = 20
        fig, ax = plt.subplots(figsize=(11, 2.6))
    else:
        rows = [("Centroiding in software\n(ARM A53)", cent), ("Centroiding in FPGA\n(this design)", 0.0)]
        fs = 14
        fig, ax = plt.subplots(figsize=(10, 3.6))
    step = 0.5 if POSTER else 1.0       # row spacing; poster rows sit closer
    for r, (name, c) in enumerate(rows):
        i = r * step
        bh = 0.32 if POSTER else 0.5
        ax.barh(i, c, color=ORANGE, height=bh, edgecolor="white", linewidth=2,
                label="Centroiding" if i == 0 else None)
        ax.barh(i, BUDGET_MS - c, left=c, color=BLUE, height=bh, edgecolor="white", linewidth=2,
                label=("Free for classify + track" if POSTER else "Left for classification + tracking") if i == 0 else None)
        if c:
            ax.text(c / 2, i, "%.1f ms" % c, ha="center", va="center", color="white", fontweight="bold",
                    fontsize=fs if POSTER else None)
        ax.text(BUDGET_MS + 0.4, i, "%.1f ms left" % (BUDGET_MS - c), va="center", fontsize=fs)
    ax.set_yticks([r * step for r in range(len(rows))], [r[0] for r in rows])
    if POSTER:
        ax.set_ylim(-0.25, step * (len(rows) - 1) + 0.25)
    ax.invert_yaxis()
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    if POSTER:
        ax.set_xlim(0, BUDGET_MS * 1.45)
        ax.set_xticks([0, 10, 20, 30])
        ax.tick_params(labelsize=fs)
        ax.set_xlabel("ms per frame (budget 33.3 ms)", fontsize=fs)
        ax.spines["bottom"].set_bounds(0, BUDGET_MS)
        # title and legend start at the left edge of the row labels
        fig.canvas.draw()
        left = min(t.get_window_extent().x0 for t in ax.get_yticklabels())
        x0 = fig.transFigure.inverted().transform((left, 0))[0]
        ax0 = ax.transAxes.inverted().transform((left, 0))[0]
        fig.suptitle("FPGA frees the frame budget", x=x0, y=1.08, ha="left", fontsize=fs + 4, fontweight="bold")
        ax.legend(loc="upper left", bbox_to_anchor=(ax0, -0.62), ncol=2, fontsize=fs - 1,
                  borderaxespad=0, borderpad=0, handletextpad=0.5)
    else:
        ax.set_xlim(0, BUDGET_MS * 1.22)
        ax.set_xlabel("ms per 1080p frame (budget at 30 fps = 33.3 ms)")
        ax.set_title("FPGA centroiding frees the whole frame budget for the ARM")
        ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.32), ncol=2)
    save(fig, "1_frame_budget.png")


def fig_ps_time(timing):
    """Mean PS time per frame by stage, calm vs busy stretches of the video."""
    calm = [t for t in timing if t["classify"][1] < 8 and t["classify"][0] > 1]
    busy = [t for t in timing if t["classify"][1] >= 15]

    def mean(group, k):
        return sum(t[k][1] for t in group) / len(group)

    groups = [("Calm scenes", calm), ("Busy scenes\n(many objects)", busy)]
    stages = [("Classify", ["classify"], BLUE), ("Telemetry (UART)", ["telemetry"], ORANGE),
              ("Read + track + other", ["read", "track", "memory"], AQUA)]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for i, (name, g) in enumerate(groups):
        left = 0
        for label, keys, color in stages:
            v = sum(mean(g, k) for k in keys)
            ax.barh(i, v, left=left, color=color, height=0.5, edgecolor="white", linewidth=2,
                    label=label if i == 0 else None)
            if v > 3:
                ax.text(left + v / 2, i, "%.1f" % v, ha="center", va="center", color="white", fontweight="bold")
            left += v
        ax.text(left + 0.6, i, "%.1f ms" % left, va="center", fontsize=14)
    worst = max(t["total"][2] for t in timing)
    budget_line(ax)
    ax.set_yticks(range(len(groups)), [g[0] for g in groups])
    ax.invert_yaxis()
    ax.set_xlim(0, 50)
    ax.set_xlabel("mean ms per frame on the ARM A53 (300-frame windows)")
    ax.set_title("ARM time per frame: classification is the bottleneck", pad=30)
    ax.text(0.99, 0.62, "worst single frame: %.0f ms" % worst, transform=ax.transAxes, ha="right",
            fontsize=13, color=TEXT2)
    ax.legend(loc="upper center", bbox_to_anchor=(0.4, -0.3), ncol=3)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    save(fig, "2_ps_time_per_frame.png")


def fig_drops(frames):
    """Dropped frames per 10 s over the 12-minute run."""
    have = set(frames)
    first, last = frames[0], frames[-1]
    BIN = 300                                           # 10 s at 30 fps
    xs, ys = [], []
    for b in range(first, last + 1, BIN):
        xs.append((b - first) / 30 / 60)
        ys.append(sum(1 for f in range(b, min(b + BIN, last + 1)) if f not in have))
    total = sum(ys)
    fig, ax = plt.subplots(figsize=(10, 3.8))
    ax.bar(xs, ys, width=BIN / 30 / 60 * 0.8, align="edge", color=BLUE)
    grid(ax, "y")
    ax.set_xlabel("minutes into the run")
    ax.set_ylabel("dropped frames per 10 s")
    ax.set_xlim(0, xs[-1] + BIN / 30 / 60)
    ax.set_ylim(0, max(ys) * 1.45)
    ax.set_title("Drops cluster at the busy start of each loop" if POSTER else "Frame drops cluster at the busy start of each video loop")
    ax.text(0.99, 0.97, ("{:,} of {:,} frames dropped ({:.1f}%)\none cluster per 60 s loop, no growth over {:.0f} min" if POSTER else
                         "{:,} of {:,} frames dropped ({:.1f}%), one cluster per 60 s loop\nno growth over {:.0f} minutes")
            .format(total, last - first + 1, 100 * total / (last - first + 1), xs[-1]),
            transform=ax.transAxes, ha="right", va="top", fontsize=13, color=TEXT2)
    save(fig, "3_frame_drops.png")


def fig_resources():
    """Device utilisation: centroiding core vs the rest of the design."""
    top, cca = hier_row("pl_ps_wrapper"), hier_row("cca_top_0")
    avail = dict(lut=117120, ff=234240, bram=144, dsp=1248)     # XCZU5EV
    rows = [("LUTs", cca["lut"] / avail["lut"], top["lut"] / avail["lut"]),
            ("Flip-flops", cca["ff"] / avail["ff"], top["ff"] / avail["ff"]),
            ("Block RAM", (cca["b36"] + cca["b18"] / 2) / avail["bram"], (top["b36"] + top["b18"] / 2) / avail["bram"]),
            ("DSPs", cca["dsp"] / avail["dsp"], top["dsp"] / avail["dsp"])]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for i, (name, c, t) in enumerate(rows):
        ax.barh(i, 100 * c, color=BLUE, height=0.55, edgecolor="white", linewidth=2,
                label=("Centroiding core" if POSTER else "Centroiding core (cca_top)") if i == 0 else None)
        ax.barh(i, 100 * (t - c), left=100 * c, color=LIGHT_GREY, height=0.55, edgecolor="white", linewidth=2,
                label="Rest of design (HDMI RX, AXI, PS interface)" if i == 0 else None)
        ax.text(100 * t + 0.4, i, "%.1f%% core  /  %.1f%% total" % (100 * c, 100 * t), va="center", fontsize=13)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.invert_yaxis()
    ax.set_xlim(0, 40)
    ax.set_xlabel("% of the Zynq UltraScale+ XCZU5EV")
    ax.set_title("The centroiding core uses under 4% of the FPGA")
    grid(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.22), ncol=2)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    save(fig, "4_fpga_resources.png")


def fig_power():
    """Estimated on-chip power by part."""
    p = power_rows()
    total = p["Total"]
    parts = [("ARM processing system", p["PS8"] + p["PS Static"]),
             ("HDMI receiver (incl. transceivers)", p["hdmi_in"]),
             ("FPGA static", p["PL Static"]),
             ("Centroiding core" if POSTER else "Centroiding core (cca_top)", p["cca_top_0"])]
    parts.append(("Other", total - sum(v for _, v in parts)))
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for i, (name, v) in enumerate(parts):
        ax.barh(i, v, color=BLUE if "Centroiding" in name else GREY, height=0.6)
        ax.text(v + 0.03, i, "%.3f W" % v if v < 0.1 else "%.2f W" % v, va="center", fontsize=13,
                fontweight="bold" if "Centroiding" in name else None)
    ax.set_yticks(range(len(parts)), [n for n, _ in parts])
    ax.invert_yaxis()
    ax.set_xlim(0, 3.3)
    ax.set_xlabel("watts (Vivado estimate)")
    ax.set_title("Power: the centroiding core costs ~34 mW of %.2f W" % total)
    grid(ax)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    save(fig, "5_power.png")


def fig_accuracy():
    """Classification accuracy, board vs host references (classify_check.py on run7)."""
    rows = [("Board (FPGA + ARM)\n12-min live run", 0.9745, 0.9907),
            ("Same code on PC,\nsame pixel-rounded input", 0.9760, 0.9908),
            ("Same code on PC,\nexact positions at 60 fps", 1.0000, 0.9999)]
    fig, ax = plt.subplots(figsize=(10, 4.4))
    for i, (name, tpr, tnr) in enumerate(rows):
        ax.plot([tpr, tnr], [i, i], color=LIGHT_GREY, linewidth=2, zorder=1)
        ax.scatter(tpr, i, s=140, color=BLUE, edgecolor="white", linewidth=2, zorder=3,
                   label="Debris found (TPR)" if i == 0 else None)
        ax.scatter(tnr, i, s=140, color=ORANGE, edgecolor="white", linewidth=2, zorder=3,
                   label="Stars rejected (TNR)" if i == 0 else None)
        if abs(tpr - tnr) < 0.002:
            ax.text(max(tpr, tnr) + 0.0012, i, "both %.3f" % min(tpr, tnr), ha="left", va="center", fontsize=13)
        else:
            lo, hi = sorted([(tpr, "%.3f" % tpr), (tnr, "%.3f" % tnr)])
            ax.text(lo[0] - 0.0012, i, lo[1], ha="right", va="center", fontsize=13)
            ax.text(hi[0] + 0.0012, i, hi[1], ha="left", va="center", fontsize=13)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.set_xlim(0.965, 1.009)
    ax.set_xticks([0.97, 0.98, 0.99, 1.0])
    ax.set_ylim(len(rows) - 0.4, -0.6)
    ax.set_xlabel("rate (1.0 = perfect)")
    ax.set_title("Accuracy matches the reference; the gap is the 30 fps pixel input")
    grid(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.4, -0.22), ncol=2)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    save(fig, "6_accuracy.png")


def fig_still(frame=2279, lead=40):
    """One annotated frame of the board's output (render_run.py)."""
    with tempfile.TemporaryDirectory() as tmp:
        mp4 = os.path.join(tmp, "clip.mp4")
        subprocess.run(["python3", os.path.join(ROOT, "scripts", "render_run.py"),
                        os.path.join(RUNS, "run7.csv.gz"), "-o", mp4, "--frames", str(frame - lead), str(frame),
                        "--truth", os.path.join(ROOT, "original_data", "truth", "SampleDataRun9.csv.gz")],
                       check=True, capture_output=True)
        out = os.path.join(OUT, "7_annotated_frame.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mp4, "-vf", "reverse", "-frames:v", "1", out],
                       check=True)
        print("wrote", os.path.relpath(out, ROOT))


def fig_input(video_frame=154):
    """The source video frame the board saw as its frame 2279 (fig_still):
    SampleDataRun9.mp4 frame 154 (0-based) = truth frame 155, which matches all
    123 of the board's centroids (classify_check.align). Each spot is one pixel,
    so they are grown to 5x5 (two 3x3 dilations) to stay visible when scaled down."""
    out = os.path.join(OUT, "7_input_frame.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y",
                    "-i", os.path.join(ROOT, "original_data", "video", "SampleDataRun9.mp4"),
                    "-vf", "select=eq(n\\,%d),format=gray,dilation,dilation" % video_frame,
                    "-frames:v", "1", out], check=True)
    print("wrote", os.path.relpath(out, ROOT))


def poster_mode():
    """Same figures on a smaller canvas: every text size stays in points, so
    relative to the figure it is POSTER_SHRINK times larger."""
    global OUT, POSTER
    OUT = os.path.join(RES, "figures", "poster")
    POSTER = True
    subplots = plt.subplots

    def smaller(*a, **k):
        w, h = k.get("figsize", plt.rcParams["figure.figsize"])
        k["figsize"] = (w / POSTER_SHRINK, h / POSTER_SHRINK)
        return subplots(*a, **k)
    plt.subplots = smaller


def main():
    poster = "--poster" in sys.argv[1:]
    if poster:
        poster_mode()
    os.makedirs(OUT, exist_ok=True)
    timing, frames, sw = read_log()
    fig_budget(sw)
    fig_ps_time(timing)
    fig_drops(frames)
    fig_resources()
    fig_power()
    fig_accuracy()
    if not poster:
        fig_still()
        fig_input()


if __name__ == "__main__":
    main()
