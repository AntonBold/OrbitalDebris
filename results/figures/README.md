# Figures

Three sets, all made from the same board run (**run7**, 2026-11-30):

- **Top level (`1_…` to `7_…`):** poster figures, the argument for the design (speed, cost, accuracy). Made by `scripts/make_figures.py`.
- **`poster/`:** the versions on the demo poster, with larger text: `1_…` to `6_…` from `make_figures.py --poster`, plus `classification_bars.png` (MATLAB baseline vs board as paired bars: TPR, TNR and the precision of each label, unknowns counted as objects) and `confusion_baseline_vs_board.png` (panels (a) and (d) of the four-way comparison below) from `make_baseline_figures.py --poster`.
- **`baseline_style/`:** classification results drawn in the same format as the professor's MATLAB figures (`original_matlab/Tracker.m`), so they can be compared side by side. Made by `scripts/make_baseline_figures.py`.

Both scripts need `pip install matplotlib`. Numbers are also tabled in `docs/evaluation_results.md`.

## The data behind everything

| File | What it is |
| --- | --- |
| `results/test_runs/run7.csv.gz` | **The board's output.** Every centroid the FPGA found, the label the ARM gave it (object / star / unknown) and its track id, for every frame. 12.4 min of the Run 9 video played over HDMI in a loop (14 passes, 22,276 frames). |
| `results/test_runs/run7.log` | The board's text output from the same run: per-stage ARM timing every 300 frames, the software-centroiding benchmark, dropped-frame markers. |
| `original_data/truth/SampleDataRun9.csv.gz` | **Ground truth** from the simulation: the true position and true label of every spot in every frame of the Run 9 video (3,600 frames at 60 fps). Essentially the data the professor's MATLAB was given. |
| `results/reports/utilization*.txt`, `power.txt`, `timing.txt` | Vivado reports for the bitstream run7 used. |

Run 9 is "slow Z-axis rotation". Class 0 = star, 1 = object (debris), as in the professor's figures.

**How board output is scored against truth:** the board plays the video at 30 fps while the truth is 60 fps, and the board drops frames, so first each board frame is matched to the truth frame it showed (the one whose spots line up with the board's centroids). Then each board centroid is paired with the true spot within 1 pixel of it; that spot's true label is what the board's label is checked against. Centroids with no true spot within 1 pixel are left out. The first 10 frames of each pass through the video are left out too, because the classifier needs 10 frames of history before it labels anything (the professor's figures likewise leave out the first d frames). This is `scripts/classify_check.py`.

---

## Poster figures

### `1_frame_budget.png`: FPGA centroiding frees the whole frame budget

At 30 fps there are 33.3 ms per frame. The top bar is what happens if the ARM does the centroiding itself: finding the bright pixels, grouping them into spots and computing each spot's centre (`src/sw/sw_cca.c`, the same work the FPGA does) takes **30.2 ms** per 1080p frame on the board's ARM A53, leaving 3.1 ms for classification and tracking. The bottom bar is our design: the FPGA does it as the video streams in, so the ARM spends no time on it and has all 33.3 ms.

*Data:* the `sw_bench` line in `run7.log`. At startup the board timed the software version on 3 real frames from the Run 9 video, 10 times each (mean of 30). It found the same 123 / 118 / 117 spots as the FPGA's reference model, so it does the same job.

### `2_ps_time_per_frame.png`: where the ARM's time goes

Mean ARM time per frame, split by stage, in calm and busy parts of the video, against the 33.3 ms budget. **Classify** is the debris/star classifier, **Telemetry** is sending each frame's results over the UART at 1.5 Mbaud, **Read + track + other** is reading the FPGA's results, tracking and bookkeeping (under 0.3 ms together, the thin sliver).

*Data:* the `timing` lines in `run7.log`; each reports min/mean/max per stage over 300 frames. A 300-frame window counts as **calm** when its classify mean is under 8 ms and **busy** when it is 15 ms or more; the bars average the window means. In busy parts of the video (the first ~16 s of each loop, up to ~16 debris objects) classification takes 25 ms on average and the total reaches the budget; the worst single frame took 283 ms. That is what causes the dropped frames in figure 3.

### `3_frame_drops.png`: frame drops over the run

Frames the ARM did not get to, per 10 s, over the 12.4-minute run. Drops come in one cluster per 60 s video loop (the busy start of the video, figure 2) and do not grow over time; there are almost none elsewhere. 1,636 of 22,276 frames (7.3%) in total.

*Data:* gaps in the frame numbers in `run7.log` (the FPGA numbers every frame; a missing number is a frame the ARM skipped).

### `4_fpga_resources.png`: FPGA cost

How much of the FPGA (Zynq UltraScale+ XCZU5EV) the design uses. Blue is our centroiding core (`cca_top`: grouping pixels into spots and summing each spot's coordinates); grey is everything else (the HDMI receiver, the AXI interconnect, the interface to the ARM). The core uses **3.8% of the LUTs**, 1.1% of the flip-flops, one small block RAM and no DSPs. Block RAM is counted in 36 Kb tiles (a RAMB18 is half a tile).

*Data:* `results/reports/utilization_hier.txt` (`cca_top_0` vs the whole design).

### `5_power.png`: power

Estimated on-chip power, 3.74 W in total. The centroiding core is **~34 mW**. The ARM processing system dominates (2.80 W, including its static power); the HDMI receiver figure includes its transceivers.

*Data:* `results/reports/power.txt`. This is Vivado's estimate from default switching activity (it rates it "low confidence"), not a measurement; quote it as an estimate. "Other" is the total minus the listed parts.

### `6_accuracy.png`: classification accuracy

Two rates per row: **debris found (TPR)**, the share of real debris labelled as debris, and **stars rejected (TNR)**, the share of real stars labelled as stars. Each is the mean over frames of that frame's rate (as the professor's `getClassificationPerformance` computes it), so it differs slightly from the overall percentages in the confusion matrices.

- **Board (FPGA + ARM), 12-min live run:** the board's own labels, `run7.csv.gz`, scored against truth as above.
- **Same code on PC, same pixel-rounded input:** our classifier on the laptop, given the true positions rounded to whole pixels, only on the frames the board saw. This is panel (c) of the comparison figure below.
- **Same code on PC, exact positions at 60 fps:** our classifier on the laptop, given the exact true positions for every frame. Panel (b) below.

The board matches the PC with the same input; the gap to 1.0 comes from the input (whole pixels, 30 fps), see the comparison below.

*Data:* `scripts/classify_check.py` on run7 (values copied into the script, since it takes ~8 min).

### `7_annotated_frame.png`: one frame of the board's output

Board frame 2279 redrawn from `run7.csv.gz` by `scripts/render_run.py`: grey dots are spots the board labelled stars, coloured boxes are debris with their track id (`#585` etc.) and a dotted trail of where that track has been. The bar at the top gives the frame's counts and, checked against truth, this frame's hits and errors (10 debris found, 0 false alarms, 0 missed) and the running TPR/TNR of the clip. Errors would show as a red **FP** (a star called debris) or a red ring with **MISS** (debris called a star).


### `7_input_frame.png`: the same frame as the board received it

`SampleDataRun9.mp4` frame 154 (0-based; truth frame 155), the video frame the board showed as its frame 2279: all 123 of the board's centroids land on its spots. Each spot is a single pixel in the video, grown to 5×5 here so it survives scaling down. Stars and debris look the same; telling them apart is the classifier's job.

---

## `baseline_style/`: in the format of the professor's figures

The professor's results (`orbital-debris/assets/results/SampleDataRun<N>-…/`) have three figures per run, made by `Tracker.m`: a confusion matrix, per-frame accuracy and per-frame counts, each "ul-1" (unknowns counted as objects) and "ul-0" (unknowns counted as stars). These are the same figures for the board. File names match his. The classifier can also answer "unknown" (not enough history to decide); ul-1 / ul-0 is just which side those are counted on.

### `classification-confusion-matrix-ul-1.png` / `-ul-0.png`

Same layout as MATLAB's `confusionchart`: three 2×2 blocks.

**Top-left, the counts.** Rows are what a spot really is, columns are what the board called it. Board, unknowns as objects:

| | called star (0) | called object (1) |
| --- | --- | --- |
| **really star (0)** | 1,935,323 correct | 18,088 false alarms |
| **really object (1)** | 1,343 missed debris | 75,252 correct |

**Top-right, row percentages:** of everything that really was a star (top row) or debris (bottom row), how much was labelled correctly. Star row 99.1% = stars correctly rejected (TNR); object row 98.2% = debris found (TPR), 1.8% missed.

**Bottom-left, column percentages:** of everything the board called a star (left column) or an object (right column), how much really was one. "Called star" is right 99.9% of the time. "Called object" is right **80.6%** of the time; 19.4% of the spots it calls debris are really stars. This is low even though every other number is over 98% because stars outnumber debris about 25 to 1: 0.9% of 1.95 M stars is 18,088 false alarms, a quarter of everything labelled debris. (The professor's Run 9: 131 false alarms, 99.3%.)

*Data:* `run7.csv.gz` against truth, all 14 passes, 2.03 M scored spots. ul-0 differs only in that the 419 unknown debris spots move from "called object" to "called star".

### `classification-accuracy-ul-1.png` / `-ul-0.png`

Per frame, the share of that frame's spots the board labelled correctly, y-axis 0.95 to 1 as in the professor's figure. The x-axis is the truth frame (1 to 3600, the 60 fps video), for one complete pass through the video (the longest unbroken pass in run7, 1,765 board frames; the board shows about every second truth frame). Most frames have one or two wrong spots out of ~120, hence the steps at ~0.99 and ~0.98.

### `classification-unknown-numbers.png`

Per frame of the same pass: **Target Objects** (blue), how many real debris objects the truth has; **Output Objects** (orange), how many spots the board labelled debris; **Output Unknowns** (yellow), how many it labelled unknown. Unknowns only appear at the very start, while the classifier builds up its 10 frames of history. Orange spikes above blue are frames with false alarms (stars called debris). Blue showing above orange would be missed debris.

### `comparison-confusion-matrix-ul-1.png` / `-ul-0.png`: the four-way comparison

Four confusion matrices in the same layout. They change one thing at a time, so they show **where accuracy is lost**:

| Panel | Spot positions come from | Frames | Classifier | Runs on |
| --- | --- | --- | --- | --- |
| (a) MATLAB baseline | truth file, exact | every frame, 60 fps | professor's `Tracker.m`, d = 1 | his PC |
| (b) Our C code, exact positions | truth file, exact | every frame, 60 fps | our C classifier (`src/sw`), d = 5 | laptop |
| (c) Our C code, board's input | truth file, **rounded to whole pixels** | **only the frames the board saw** (~30 fps, with its drops) | our C classifier, d = 5 | laptop |
| (d) FPGA + ARM board, live | **the board's own centroids** (`run7.csv.gz`) | the frames the board saw | our C classifier, d = 5 | the board's ARM |

**Where (b) and (c) come from.** Neither is a separate board run, and neither uses the board's centroids. Both take the true spot positions from the truth file and run our classifier code (the same C source that runs on the ARM, compiled for the laptop) on them. run7 is used only to know *which video frames* to use: the board looped the video 14 times and dropped some frames, so the script looks up which truth frames each pass covered and which ones the board actually saw. Then:

- **(b):** every truth frame in those passes (60 fps), exact positions. 35,622 frames, so its counts are ~10× the professor's single pass.
- **(c):** only the truth frames the board saw, each position rounded to a whole pixel, which is the form the FPGA produces from the HDMI video. This is what the board *should* get if its centroiding were perfect.

Both are computed by `scripts/classify_check.py` on run7 ("HOST e" and "HOST d" in its output) and copied into the script.

**What the comparison shows:**

- **(a) vs (b): the C port is correct.** Same input as the professor's MATLAB, essentially the same result (100% / 100%, precision 99.6% vs 99.3%).
- **(c) vs (d): the FPGA and ARM add no error.** The board gives the same result as software given perfect whole-pixel centroids for the same frames (99.1% / 98.0% vs 99.1% / 98.2%; precision 80.7% vs 80.6%).
- **(b) vs (c): the whole drop is the input.** Same code; only the positions (whole pixels) and frame rate (30 fps instead of 60) changed. The classifier tells debris from stars by how each spot moves between frames. Stars move a fraction of a pixel per frame; rounded to whole pixels their motion becomes a jittery 0-or-1-pixel jump, so some stars look like they move inconsistently and get flagged as debris. Using every second frame makes each step coarser.

Note the rounding happens in the video itself: every star and debris object is drawn as a single pixel, so the FPGA's centroid is already the exact pixel and there is nothing finer to send. Recovering the accuracy needs a better input (higher resolution, 60 fps over HDMI, or objects drawn across several pixels so a centre can land between pixels) or classifier settings that tolerate it (a larger d; d = 5 instead of 1 already helps).

The professor's Run 9 folder used d = 1; (b) to (d) use d = 5, the board's setting.

---

## Regenerating

```bash
python3 scripts/make_figures.py             # top-level figures (~20 s)
python3 scripts/make_baseline_figures.py    # baseline_style/ (~10 min the first time, then seconds)
python3 scripts/make_figures.py --poster    # poster/ versions of the top-level figures
python3 scripts/make_baseline_figures.py --poster   # poster/classification_bars.png, confusion_baseline_vs_board.png
```

`make_baseline_figures.py` caches the per-centroid scoring of run7 in `results/test_runs/run7_scored.csv.gz`; delete it to redo the matching. Values copied from `classify_check.py` (figure 6 and panels (b)/(c)) need updating by hand if run7 is replaced.
