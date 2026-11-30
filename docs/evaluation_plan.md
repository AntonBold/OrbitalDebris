# Evaluation Plan: Accuracy, Real-Time Performance, Cost vs Software-Only

**Date:** 2026-11-23 · **Demo:** 2026-12-11 (freeze 2026-12-04)

**Goal:** show the design is accurate, real-time and efficient, and compare it with doing the whole pipeline in software.

## Measurements

| # | Measurement | Method | Owner | Status |
| --- | --- | --- | --- | --- |
| 1 | **Accuracy**: board vs C on host vs MATLAB | One table from what exists: `test_harness` Runs 1/5/10 (C vs MATLAB), board `results/run5.csv` (`scripts/classify_check.py`), tracking parity (`scripts/track_check.py`), board tracking `results/run6.csv` (`scripts/board_track_check.py`) | Claude | data in hand |
| 2 | **PL centroiding time per frame** | Analytic: 1 px/clk at 75 MHz, results a few cycles after the frame's last pixel (frame streams in ~27.6 ms at 1080p30 line rate). Confirm with the ILA (VER-2) | Adam / Anthony | to do |
| 3 | **PS time per frame**: classify, track, telemetry | A53 generic timer (`src/sw/include/ps_timer.h`, 30 MHz, checked against the system counter over 10 s) around each stage in `main.c`; min/mean/max every 300 frames, in `results/run7.log` | Claude (code), Adam (board run) | done (run7) |
| 4 | **Software-only baseline** | Same threshold + 4-connected CCL + centroids in C (`src/sw/sw_cca.c`, single pass + union-find; exact match to `cca_golden.py`, `scripts/sw_cca_check.py`) on 3 Run 9 frames (`scripts/sw_cca_frames.py` → `results/sw_frames.bin`): (a) A53, `xsdb scripts/run_board.tcl results/sw_frames.bin` (`src/sw/sw_bench.c`); (b) laptop, `scripts/sw_cca_bench.c`; (c) the advisor's `Tracker.getCentroids` in MATLAB, `scripts/golden/sw_cca_matlab.m` (needs Image Processing Toolbox). ms per 1920×1080 frame vs item 2 | Claude (code), Adam (board run) | (a) done (run7), (b) done; (c) needs the toolbox |
| 5 | **FPGA cost** | Vivado utilisation (LUT/FF/BRAM/DSP) and power reports of the HDMI build | Adam | done (`results/utilization*.txt`, `power.txt`, `timing.txt`) |
| 6 | **Robustness** | 10-minute soak (dropped frames, `frames_skipped`), HDMI replug | Adam | done (run7) |

**Main comparison for the report:** item 4 (software CCL on the A53, ms per frame) against item 2 (PL at line rate). That's the core argument for putting centroiding in the FPGA.

## Results

See [`evaluation_results.md`](evaluation_results.md).

## Order

1. Items 3 and 4: code (Claude).
2. ~~One lab session: run7~~ done 2026-11-30. Still open: item 4c (MATLAB toolbox), item 2 (ILA).
3. Tables and figures for the report (Claude), from `results/` and `evaluation_results.md`.
