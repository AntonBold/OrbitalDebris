#!/usr/bin/env python3
"""Board results in the format of the MATLAB baseline's figures
(original_matlab/Tracker.m: plotConfusionMatrix, plotClassificationAccuracy,
plotUnknonwNumbers), so they can be compared with the baseline's results
side by side.

    python3 scripts/make_baseline_figures.py      # writes results/figures/baseline_style/
    python3 scripts/make_baseline_figures.py --poster   # (a) baseline vs (d) board, big text,
                                                        # results/figures/poster/

Input: results/test_runs/run7.csv.gz (board, Run 9 video over HDMI) and the Run 9
truth. Board centroids are matched to truth spots as in classify_check.py
(the first 10 frames of each segment are left out, like the baseline leaves
out the first d). The per-centroid scores are cached in
results/test_runs/run7_scored.csv.gz (the matching takes ~7 min); delete it to redo.

Class 0 = star, 1 = object, as in the baseline. "Unknowns are objects"
(ul 1) / "are stars" (ul 0) maps the classifier's unknown label either way.
Needs matplotlib.
"""

import collections
import csv
import gzip
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import to_rgb  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from classify_check import load, align, segments, scored_frames  # noqa: E402

RES = os.path.join(ROOT, "results")
OUT = os.path.join(RES, "figures", "baseline_style")
BOARD = os.path.join(RES, "test_runs", "run7.csv.gz")
TRUTH = os.path.join(ROOT, "original_data", "truth", "SampleDataRun9.csv.gz")
CACHE = os.path.join(RES, "test_runs", "run7_scored.csv.gz")
SKIP = 10

# MATLAB default colours (confusionchart and area plots)
M_BLUE, M_ORANGE, M_YELLOW = "#0072BD", "#D95319", "#EDB120"
CM_DIAG, CM_OFF = to_rgb("#0072BD"), to_rgb("#D95319")

# The baseline's Run 9 confusion matrices (assets/results/SampleDataRun9-d-1-...:
# classification-confusion-matrix-ul-1/ul-0), Tracker.m on the exact
# simulation positions at 60 fps. Rows = true class 0, 1.
BASELINE = {1: [[406556, 131], [0, 18970]], 0: [[406556, 131], [5, 18965]]}

# Our C classifier replayed on the PC (scripts/classify_check.py on run7, HOST e
# and HOST d; it gives no unknowns there, so ul 0 and 1 are the same).
#   exact: truth positions, every frame at 60 fps (as the baseline's input)
#   pixel: truth positions rounded to whole pixels, the frames the board saw
HOST_EXACT = [[4024714, 572], [0, 160453]]
HOST_PIXEL = [[1935472, 17959], [1513, 74857]]

plt.rcParams.update({
    "font.family": ["Helvetica", "Arial", "DejaVu Sans"], "font.size": 16,
    "axes.titleweight": "bold", "axes.titlesize": 18, "savefig.dpi": 300,
    "savefig.bbox": "tight", "savefig.facecolor": "white",
})


# ---------------------------------------------------------------- scoring

def score():
    """[(board frame, truth frame, scored, pred, truth label or None)] per centroid."""
    if not os.path.exists(CACHE):
        print("matching board centroids to truth (~7 min, cached afterwards)...")
        board, truth = load(BOARD), load(TRUTH)
        aligned = align(board, truth)
        _, pieces = segments(board, aligned)
        keep = set(scored_frames(pieces, SKIP))
        with gzip.open(CACHE, "wt") as f:
            w = csv.writer(f)
            for bf, cents in board.items():
                tf, labels = aligned[bf]
                for c, t in zip(cents, labels):
                    w.writerow([bf, -1 if tf is None else tf, int(bf in keep), c[2], -9 if t is None else t])
    rows = []
    with gzip.open(CACHE, "rt") as f:
        for bf, tf, sc, p, t in csv.reader(f):
            rows.append((int(bf), int(tf), sc == "1", int(p), None if t == "-9" else int(t)))
    return rows


def as_class(pred, ul):
    return ul if pred == -1 else pred


def confusion(rows, ul):
    cm = [[0, 0], [0, 0]]
    for _, _, sc, p, t in rows:
        if sc and t is not None:
            cm[t][as_class(p, ul)] += 1
    return cm


def longest_pass(rows):
    """Board frames of the longest unbroken pass through the video."""
    tf_of = {}
    for bf, tf, _, _, _ in rows:
        tf_of[bf] = tf
    passes, cur, last = [], [], None
    for bf in sorted(tf_of):
        tf = tf_of[bf]
        if tf < 0:
            continue
        if last is not None and tf < last - 30:
            passes.append(cur)
            cur = []
        cur.append(bf)
        last = tf
    passes.append(cur)
    return set(max(passes, key=len))


# ---------------------------------------------------------------- figures

def shade(rgb, v):
    """MATLAB-like cell colour: white at v = 0, full colour at v = 1."""
    v = max(0.0, min(1.0, v))
    return tuple(1 - (1 - c) * v for c in rgb)


def draw_confusion(ax, cm, title, classes=("0", "1"), fs=15, guide=False):
    """confusionchart layout: counts, row-normalized summary on the right,
    column-normalized summary below."""
    ax.set_xlim(0, 4.15)
    ax.set_ylim(4.15, 0)
    ax.axis("off")
    big = max(max(r) for r in cm)

    def cell(x, y, color, text, light_text):
        ax.add_patch(plt.Rectangle((x, y), 1, 1, facecolor=color, edgecolor="#262626", linewidth=0.8))
        if text:
            ax.text(x + 0.5, y + 0.5, text, ha="center", va="center", fontsize=fs * min(1.0, 7 / len(text)),
                    color="white" if light_text else "black")

    for t in range(2):
        for p in range(2):
            v = cm[t][p]
            if t == p:
                col = shade(CM_DIAG, (v / big) ** 0.5 if v else 0)
            else:
                col = shade(CM_OFF, 0.12 if v else 0)
            cell(p, t, col, "{:,}".format(v) if v else "", t == p and v / big > 0.3)
    # row-normalized (per true class): correct | wrong
    for t in range(2):
        n = sum(cm[t])
        right, wrong = cm[t][t] / n, cm[t][1 - t] / n
        cell(2.15, t, shade(CM_DIAG, right), "%.1f%%" % (100 * right), right > 0.5)
        cell(3.15, t, shade(CM_OFF, wrong), "%.1f%%" % (100 * wrong) if cm[t][1 - t] else "", wrong > 0.5)
    # column-normalized (per predicted class): correct / wrong
    for p in range(2):
        n = cm[0][p] + cm[1][p]
        right, wrong = cm[p][p] / n, cm[1 - p][p] / n
        cell(p, 2.15, shade(CM_DIAG, right), "%.1f%%" % (100 * right), right > 0.5)
        cell(p, 3.15, shade(CM_OFF, wrong), "%.1f%%" % (100 * wrong) if cm[1 - p][p] else "", wrong > 0.5)
    for i in range(2):
        ax.text(-0.12, i + 0.5, classes[i], ha="right", va="center", fontsize=fs)
        ax.text(i + 0.5, 4.28, classes[i], ha="center", va="top", fontsize=fs)
    pad = 0.45 + 0.17 * (max(len(c) for c in classes) - 1) * fs / 15
    ax.text(-pad, 2.0, "True Class", rotation=90, ha="center", va="center", fontsize=fs + 1)
    ax.text(1.0, 4.62, "Predicted Class", ha="center", va="top", fontsize=fs + 1)
    ax.set_title(title, pad=8)
    if guide:   # name the summary blocks in the empty bottom-right corner
        ax.text(2.3, 2.45, "\u2191 row %: share of\n   each true class", ha="left", va="top", fontsize=fs * 0.7)
        ax.text(2.3, 3.35, "\u2190 column %: share of\n   each predicted class", ha="left", va="top", fontsize=fs * 0.7)


def save(fig, name):
    os.makedirs(OUT, exist_ok=True)
    fig.savefig(os.path.join(OUT, name))
    plt.close(fig)
    print("wrote", os.path.relpath(os.path.join(OUT, name), ROOT))


def fig_confusion(rows):
    for ul, title in ((1, "Unknowns are Objects"), (0, "Unknowns are Stars")):
        fig, ax = plt.subplots(figsize=(7.5, 6.5))
        draw_confusion(ax, confusion(rows, ul), title)
        save(fig, "classification-confusion-matrix-ul-%d.png" % ul)


def fig_comparison(rows):
    """(a) MATLAB baseline, (b) our C on the PC with the baseline's input,
    (c) our C on the PC with the board's input, (d) the board."""
    for ul, word in ((1, "objects"), (0, "stars")):
        fig, axs = plt.subplots(2, 2, figsize=(15, 15))
        fig.subplots_adjust(hspace=0.32, top=0.93)
        draw_confusion(axs[0][0], BASELINE[ul], "(a) MATLAB baseline")
        draw_confusion(axs[0][1], HOST_EXACT, "(b) Our C code, exact positions")
        draw_confusion(axs[1][0], HOST_PIXEL, "(c) Our C code, board's input")
        draw_confusion(axs[1][1], confusion(rows, ul), "(d) FPGA + ARM board, live")
        fig.suptitle("Run 9 (slow Z-axis rotation), unknowns are %s" % word, fontsize=20, y=0.995)
        fig.text(0.5, 0.0,
                 "(a) Tracker.m, exact simulation positions, 60 fps, d = 1.   (b)-(d) the C classifier (src/sw), "
                 "d = 5 as on the board; (b) on the same input as (a).\n(c) the C classifier on the truth positions rounded to whole pixels at 30 fps, "
                 "the frames the board saw.   (d) the board: FPGA centroids,\nC classifier on the ARM, 12.4 min "
                 "of live HDMI (14 passes). (c) = (d): the drop from (b) comes from the whole-pixel 30 fps input, "
                 "not the hardware.", ha="center", va="top", fontsize=12.5, color="#404040")
        save(fig, "comparison-confusion-matrix-ul-%d.png" % ul)


def per_frame(rows, frames):
    """truth frame -> (correct ul0, correct ul1, matched, out objects, out unknowns)"""
    d = collections.defaultdict(lambda: [0, 0, 0, 0, 0])
    for bf, tf, _, p, t in rows:
        if bf not in frames:
            continue
        r = d[tf]
        if t is not None:
            r[0] += as_class(p, 0) == t
            r[1] += as_class(p, 1) == t
            r[2] += 1
        r[3] += p == 1
        r[4] += p == -1
    return d


def fig_accuracy(rows, frames):
    d = per_frame(rows, frames)
    tfs = sorted(t for t in d if d[t][2])
    for ul, title in ((1, "Unknowns are Objects"), (0, "Unknowns are Stars")):
        acc = [d[t][ul] / d[t][2] for t in tfs]
        fig, ax = plt.subplots(figsize=(10, 6.5))
        ax.fill_between(tfs, acc, 0, step="post", color=M_BLUE, alpha=0.9, linewidth=0)
        ax.set_ylim(0.95, 1)
        ax.set_yticks([0.95, 0.99, 1], ["0.95", "0.99", "1"])
        ax.set_xlim(1, 3600)
        ax.set_xticks([1, 3600])
        ax.set_xlabel("Frame")
        ax.set_ylabel("Accuracy")
        ax.set_title(title + " (board, one pass)")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        save(fig, "classification-accuracy-ul-%d.png" % ul)


def fig_numbers(rows, frames):
    d = per_frame(rows, frames)
    truth = load(TRUTH)
    tfs = sorted(d)
    target = [sum(1 for s in truth[t] if s[2] == 1) for t in tfs]
    out_obj = [d[t][3] for t in tfs]
    out_unk = [d[t][4] for t in tfs]
    fig, ax = plt.subplots(figsize=(10, 6.5))
    for ys, color, name in ((target, M_BLUE, "Target Objects"), (out_obj, M_ORANGE, "Output Objects"),
                            (out_unk, M_YELLOW, "Output Unknowns")):
        ax.fill_between(tfs, ys, 0, step="post", color=color, alpha=0.9, linewidth=0, label=name)
    ax.set_xlim(1, 3600)
    ax.set_xticks([1, 3600])
    ax.set_ylim(0, None)
    ax.set_xlabel("Frame")
    ax.set_ylabel("Number")
    ax.set_title("Board, one pass")
    ax.legend(loc="upper right", frameon=True, edgecolor="#262626", fancybox=False)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    save(fig, "classification-unknown-numbers.png")


def fig_poster(rows):
    """Poster version: (a) baseline and (b) board only, unknowns as objects,
    classes named, large text."""
    global OUT
    OUT = os.path.join(RES, "figures", "poster")
    fig, axs = plt.subplots(1, 2, figsize=(14, 6.2))
    fig.subplots_adjust(wspace=0.55)
    names = ("Star", "Object")
    draw_confusion(axs[0], BASELINE[1], "(a) MATLAB baseline", names, fs=20, guide=True)
    draw_confusion(axs[1], confusion(rows, 1), "(b) FPGA + ARM board, live", names, fs=20, guide=True)
    for ax in axs:
        ax.title.set_fontsize(22)
    keys = [plt.Rectangle((0, 0), 1, 1, facecolor=CM_DIAG, edgecolor="#262626"),
            plt.Rectangle((0, 0), 1, 1, facecolor=shade(CM_OFF, 0.6), edgecolor="#262626")]
    fig.legend(keys, ["Correct (darker = larger share)", "Misclassified"], loc="lower center",
               ncol=2, fontsize=18, frameon=False, bbox_to_anchor=(0.5, -0.1))
    save(fig, "confusion_baseline_vs_board.png")


def fig_poster_bars(rows):
    """Poster: the confusion matrices' four rates as paired bars, MATLAB vs board.
    Same font and colours as make_figures.py's poster figures."""
    global OUT
    OUT = os.path.join(RES, "figures", "poster")

    def rates(cm):
        (ss, so), (os_, oo) = cm          # rows = true star, object; cols = predicted
        return [100 * oo / (oo + os_), 100 * ss / (ss + so), 100 * oo / (oo + so), 100 * ss / (ss + os_)]

    metrics = ["Debris found\n(true positive rate)", "Stars rejected\n(true negative rate)",
               "Debris labels correct\n(precision)", "Star labels correct\n(precision)"]
    series = [("MATLAB baseline (exact positions, 60 fps)", rates(BASELINE[1]), "#f47230"),
              ("FPGA + ARM board (live 1080p30 HDMI)", rates(confusion(rows, 1)), "#257de0")]
    with plt.rc_context({"font.family": "DejaVu Sans"}):
        fig, ax = plt.subplots(figsize=(12, 6))
        w = 0.22
        for k, (name, vals, col) in enumerate(series):
            xs = [i + (k - 0.5) * (w + 0.1) for i in range(len(metrics))]
            ax.bar(xs, vals, width=w, color=col, label=name)
            for x, v in zip(xs, vals):
                ax.text(x, v + 1.5, "%.1f%%" % v, ha="center", va="bottom", fontsize=13, fontweight="bold")
        ax.set_xticks(range(len(metrics)), metrics, fontsize=16)
        ax.set_ylim(0, 112)
        ax.set_yticks(range(0, 101, 25), ["%d%%" % y for y in range(0, 101, 25)], fontsize=16)
        ax.set_ylabel("Rate (%)", fontsize=18)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.tick_params(axis="x", length=0)
        ax.set_title("Debris vs. Star Classification on Run 9:\nMATLAB Baseline vs. FPGA + ARM Board",
                     loc="center", fontsize=20, fontweight="bold", pad=14)
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=1, frameon=False, fontsize=16)
        save(fig, "classification_bars.png")


def main():
    if "--poster" in sys.argv[1:]:
        rows = score()
        fig_poster(rows)
        fig_poster_bars(rows)
        return
    rows = score()
    frames = longest_pass(rows)
    print("one pass: %d board frames" % len(frames))
    for ul in (1, 0):
        print("board confusion ul-%d:" % ul, confusion(rows, ul))
    fig_confusion(rows)
    fig_comparison(rows)
    fig_accuracy(rows, frames)
    fig_numbers(rows, frames)


if __name__ == "__main__":
    main()
