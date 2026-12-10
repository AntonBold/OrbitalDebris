# Evaluation Results

**Updated:** 2026-12-09 · Plan and method: [`evaluation_plan.md`](evaluation_plan.md)

All board runs use the Run 9 video (`original_data/video/SampleDataRun9.mp4`, 60 fps) played over HDMI at 1080p30, so the board sees roughly every other frame. The demo plays `SampleDataRun9_30fps.mp4` (every other frame, lossless) instead, which gives an even 2 truth frames per board frame; no recorded run uses it yet. Runs are compared against `original_data/truth/SampleDataRun9.csv.gz`. Classifier settings: d = 5, `UNMATCHED_COST` 100, translation magnitude + translation angle + rotation centre.

## 1. Accuracy

### Classification (board)

| Run | Length | Spots scored | TPR | TNR | Notes |
| --- | --- | --- | --- | --- | --- |
| run5 | 1 pass | — | 0.983 | 0.991 | matches the host replay of the same centroids exactly |
| run7 | 12.4 min, 14 passes | 2,030,006 | 0.975 | 0.991 | |
| demo_test | 5.5 min, demo setup (two mpv windows, live viewer) | 920,693 | 0.974 | 0.991 | matches run7 |

TPR/TNR are `classify_check.py`'s per-frame means. Pooled over all of run7 with unknowns counted as objects (the convention of the MATLAB baseline's ul-1 figures, used on the poster): TPR 0.982, TNR 0.991. Pooled with unknowns counted as stars: TPR 0.977.

run7 confusion (truth \ board): object → 74,833 object, 1,343 star, 419 unknown; star → 18,088 object, 1,935,323 star.

Host reference on the same frames (run7, `classify_check.py`): truth spots rounded to the board's pixels, TPR 0.976 / TNR 0.991; exact truth spots at 60 fps, TPR 1.000 / TNR 0.9999. The gap to 1.0 comes from the board seeing whole-pixel positions at 30 fps, not from the classifier.

Reproduce: `python3 scripts/classify_check.py results/test_runs/run7.csv.gz original_data/truth/SampleDataRun9.csv.gz`

### Host C vs MATLAB baseline

- Classifier: parity with `original_matlab/Tracker.m` on the translation features (`test_harness`, Runs 1, 5, 10). GESD: 1530/1530 test vectors match MATLAB `isoutlier` (`scripts/gesd_check.c`).
- Tracker: track ids identical to MATLAB on Runs 1, 5, 10 (`scripts/track_check.py`).

### Tracking (board)

| Run | True tracks | Observations tagged | Tracks keeping one id | False tracks |
| --- | --- | --- | --- | --- |
| run6 | 130 | 96.5% | 88% | median 4 frames |
| run7 | 926 | 95.9% | 83% (766) | 4,535; median 4 frames, max 14 |

run7: 1,864 id switches over 104,049 true-object observations.

Reproduce: `python3 scripts/board_track_check.py results/test_runs/run7.csv.gz original_data/truth/SampleDataRun9.csv.gz`

## 2. PL centroiding time per frame

Not measured on hardware yet (ILA, VER-2). Design: 1 pixel per clock at 75 MHz, so the PL keeps up with the video by construction; a 1080p30 frame streams in ~27.6 ms of active video, and the PS spends 0 ms on centroiding. After the frame's last pixel, `feature_extract` dumps its tables to the BRAM before the interrupt: 2 cycles per label-table entry (1024) plus 2 per centroid, about 2,050 + 2n cycles, i.e. ~30 µs for n ≈ 120 and ~34 µs at the 256-centroid cap (from the RTL state machine; well inside vertical blanking).

## 3. PS time per frame (centroiding in the PL)

From `results/test_runs/run7.log` (`| timing` lines, 300-frame windows, A53 generic timer at 30 MHz, checked against the system counter over 10 s).

| Stage | Calm stretch (mean) | Busy stretch (window mean) | Worst frame |
| --- | --- | --- | --- |
| BRAM read | 0.16 ms | 0.16 ms | 0.19 ms |
| Classify | 4–6 ms | 20–34 ms | **271 ms** |
| Track | < 0.1 ms | < 0.1 ms | 0.37 ms |
| Telemetry (1.5 Mbaud) | 8.2 ms | 8.5 ms | 9.3 ms |
| Total | 13–15 ms | 30–43 ms | 283 ms |

Frame budget at 30 fps: 33.3 ms. The busy stretch is the first ~16 s of each video loop (up to ~16 objects plus unknowns, Hungarian matching on up to ~250 spots).

## 4. Software-only centroiding

Same threshold (grey > 64), 4-connected labelling and centroid sums in C (`src/sw/sw_cca.c`), on 3 Run 9 frames (100, 1000, 2000). Blob counts 123 / 118 / 117 on every platform, identical to the golden model (`scripts/sw_cca_check.py`, also exact on dense random frames).

| Platform | Binarise | Labelling + sums | Total per 1080p frame | Share of 33.3 ms |
| --- | --- | --- | --- | --- |
| A53 (board, bare metal, -O2) | 21.3 ms | 8.9 ms | **30.2 ms** | 91% |
| Laptop (Apple M-series, -O2) | 0.45 ms | 0.96 ms | 1.4 ms | 4% |
| MATLAB `Tracker.getCentroids` (laptop, every frame of the 30 fps video, §7) | 1.2 ms | 3.2 ms (`regionprops`) | 3.9 ms | 12% |
| PL (`cca_top`) | in the stream | in the stream | 0 ms of CPU, keeps up at line rate | 0% |

The software numbers start from a frame already in memory: without the PL, a VDMA would also have to write ~6 MB per frame to DDR, which is not counted here.

Reproduce: `xsdb scripts/run_board.tcl results/sw_frames.bin` (A53); `build/sw_cca_bench results/sw_frames.bin` (laptop).

## 5. FPGA cost (run7 bitstream, XCZU5EV)

| Block | LUTs | FFs | BRAM | DSP |
| --- | --- | --- | --- | --- |
| Whole design | 23,137 (19.8%) | 27,779 (11.9%) | 24.5 tiles (17.0%) | 6 |
| HDMI RX side (`hdmi_in`, incl. an 817-LUT debug ILA) | 13,390 | 17,863 | 7 RAMB36 + 2 RAMB18 | 0 |
| `centroiding` hierarchy | 9,290 | 9,130 | 16 RAMB36 + 1 RAMB18 | 0 |
| of which AXI interconnect | 4,598 | 6,389 | 0 | 0 |
| of which **`cca_top`** (CCL + centroid accumulation) | **4,468 (3.8%)** | **2,486 (1.1%)** | 1 RAMB18 | 0 |

The 16 RAMB36 in `centroiding` are the shared result BRAM read by the PS.

**Timing:** all constraints met. WNS +1.306 ns overall; on `clk_pl_0` (75 MHz, video and CCL) WNS +1.500 ns, i.e. ~11.8 ns worst path (~85 MHz).

**Power** (Vivado vectorless estimate, confidence low): 3.74 W on chip.

| Part | Power |
| --- | --- |
| PS (A53s, DDR, peripherals; dynamic 2.70 + static 0.11) | 2.80 W |
| HDMI RX (includes the 0.28 W GTH transceivers) | 0.43 W |
| PL static | 0.39 W |
| `centroiding` hierarchy | 0.109 W |
| of which `cca_top` | **0.034 W** |

Sources: `results/reports/utilization.txt`, `results/reports/utilization_hier.txt`, `results/reports/power.txt`, `results/reports/timing.txt`.

## 6. Robustness

From run7 (`results/test_runs/run7.log`, `results/test_runs/run7.csv.gz`):

- **Soak:** 12.4 min continuous (22,276 frames), no crash or restart.
- **Frame drops:** 1,636 (7.3%), all in the busy first ~16 s of each video loop, 100–190 per loop, no growth over the run; none in the rest of the video. Cause: classify time (§3), not telemetry.
- **HDMI replug:** stream went down and came back up; processing continued without a restart. The decoder shows a few lines of garbage while the cable is out.

## 7. Configuration comparison

Measured 2026-12-06. PC: Apple M-series laptop, `-O2`. Run 9.

| Metric | MATLAB baseline (PC) | C, software centroids (PC) | C, software centroids (A53) | PL centroids + C on A53 (board) |
| --- | --- | --- | --- | --- |
| Input | 30 fps video (centroiding); truth positions, 60 fps (classify, track) | 30 fps video | 3 Run 9 frames (§4) | Run 9 over HDMI at 1080p30 (run7) |
| Centroiding per frame | 3.9 ms mean (`getCentroids`: binarize 1.2 + `regionprops` 3.2), 5.8 ms p99 | 1.35 ms mean | 30.2 ms | 0 ms CPU; ~30 µs after the last pixel |
| Classify per frame | 4.2 ms mean | 0.61 ms mean (3.3 ms p99, 11 ms max) | 4–34 ms (as board) | 4–6 ms calm, 20–34 ms busy window, 271 ms max |
| Track per frame | 0.12 ms mean | 0.01 ms mean | < 0.1 ms (as board) | < 0.1 ms |
| Total per frame | ~8.2 ms (sum of stage means) | 1.97 ms mean, 13 ms max | 42–73 ms (sum of measured stages, incl. 8.2 ms telemetry) | 13–15 ms calm, 30–43 ms busy, incl. telemetry |
| Frames over 33.3 ms | none expected from the means (not timed end to end) | 0 | all (every frame ≥ 42 ms) | 7.3% dropped |
| TPR / TNR | 1.000 / 1.000 (pooled: 18,970/18,970; 406,556/406,687) | 0.983 / 0.991 | same centroids as PL | 0.975 / 0.991 |

Same input, classifier only: C takes 0.62 ms per frame on Run 9 truth at 60 fps (`classify_replay`, incl. CSV I/O) vs MATLAB's 4.2 ms, about 7x faster. Power per configuration needs a meter on the board's supply; the Vivado estimate (§5) doesn't depend on the software running.

Reproduce:
- PC pipeline: build and run `scripts/pc_pipeline_bench.c` (commands in its header), then `python3 scripts/classify_check.py results/pc_pipeline.csv.gz original_data/truth/SampleDataRun9.csv.gz`
- MATLAB centroiding: `Tracker.getCentroids(I, 0.1)` with `tic`/`toc` on every frame of `SampleDataRun9_30fps.mp4` (frame read excluded; 118 spots per frame)
- MATLAB classify/track: `Tracker(f, 0.1, 100, 10, 5, true, true, true, false)` on `original_data/mat/SampleDataRun9.mat`; `tic`/`toc` around `classify()` (minus the `DataReader` load) and `track()`, divided by 3,600 frames; mean of 3 runs

## Summary

Figures: `results/figures/` (`python3 scripts/make_figures.py`, `python3 scripts/make_baseline_figures.py`; `--poster` for the poster versions).

- Centroiding in the PL costs 3.8% of the device's LUTs and ~34 mW, keeps up with 1080p30 at line rate and leaves the PS free. The same work in software takes 30.2 ms per frame on the A53, 91% of the frame budget.
- Classification on the board matches the host and the MATLAB baseline; accuracy (TPR 0.975–0.983, TNR 0.991) is limited by whole-pixel 30 fps input, not by the implementation.
- Against the other configurations (§7): the MATLAB baseline takes ~8.2 ms per frame on a laptop and C on a laptop ~2 ms; on the A53 without the PL every frame misses the 33.3 ms budget (≥ 42 ms).
- The remaining real-time limit is classification in busy scenes (Hungarian matching), which drops 7% of frames in the busy part of the video.
