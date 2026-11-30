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

## Known results (2026-11-30)

- **Classification, board:** run5 (Run 9, d = 5): TPR 0.983, TNR 0.991, matching the host replay exactly. run7 (12 min, 14 passes, 2.0 M spots): TPR 0.975, TNR 0.991.
- **Host vs MATLAB:** classifier parity on the translation features; tracker identical to MATLAB on Runs 1, 5, 10.
- **Tracking, board:** run6: 96.5% of true object observations tagged, 88% of true tracks keep one id, false tracks short (median 4 frames). run7: 95.9% tagged, 83% of 926 true tracks keep one id, false tracks median 4 frames (max 14).
- **Software-only centroiding on the A53** (run7): 30.2 ms per 1080p frame (binarise 21.3 ms, labelling 8.9 ms), 91% of the 33.3 ms frame budget at 30 fps. Laptop (M-series, -O2): 1.4 ms. Blob counts identical to the golden model (123/118/117).
- **PS time per frame** (run7, centroiding done in the PL): read 0.16 ms, track < 0.1 ms, telemetry 8.2–8.6 ms at 1.5 Mbaud, classify 4–6 ms mean in calm stretches. In the first ~16 s of each video loop (many objects, Hungarian on up to ~250 spots), classify mean 20–34 ms per 300-frame window, **max 271 ms**.
- **Frame drops** (run7): 1,636 of 22,276 (7.3%), all in that busy stretch of each loop (100–190 per loop, no growth over 12 loops); none in the rest. Classification is the bottleneck; telemetry is not.
- **FPGA cost** (run7 bitstream, XCZU5EV): whole design 23,137 LUTs (19.8%), 27,779 FFs (11.9%), 24.5 BRAM tiles (17%), 6 DSPs. `cca_top` (threshold → CCL → centroids) alone: 4,468 LUTs (3.8%), 2,486 FFs (1.1%), 1 RAMB18, 0 DSPs; the `centroiding` hierarchy with its AXI interconnect, BRAM controller, interrupt controller and the 16-RAMB36 result BRAM: 9,290 LUTs. HDMI RX side: 13,390 LUTs (incl. an 817-LUT debug ILA).
- **Timing:** all constraints met. WNS +1.306 ns overall; `clk_pl_0` (75 MHz, the video/CCA clock) WNS +1.500 ns, so ~11.8 ns worst path (~85 MHz).
- **Power** (Vivado vectorless estimate, low confidence): 3.74 W on chip, of which the PS 2.70 W, HDMI RX 0.43 W, GTH transceivers 0.28 W, PL static 0.39 W; `centroiding` 0.109 W, `cca_top` 0.034 W.
- **Robustness** (run7): 12 min continuous; HDMI unplug/replug: stream came back up and processing continued without a restart. The decoder shows a few lines of garbage while the cable is out.

## Order

1. Items 3 and 4: code (Claude).
2. ~~One lab session: run7~~ done 2026-11-30. Still open: item 4c (MATLAB toolbox), item 2 (ILA).
3. Tables and figures for the report (Claude), from `results/`.
