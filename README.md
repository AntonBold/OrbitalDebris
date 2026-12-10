# Orbital Debris Tracker

FPGA-accelerated video processing pipeline for classifying and tracking orbital debris. Based on a MATLAB algorithm developed by the project advisor, reimplemented on the Digilent Genesys ZU (Zynq UltraScale+ XCZU5EV) with a pixel-domain / centroid-domain split:

- **PL (FPGA fabric, SystemVerilog):** binarized 1920×1080 video in, streaming connected-component analysis (single-pass CCL + per-object area and coordinate sums), results written to a shared BRAM, one interrupt per frame.
- **PS (ARM Cortex-A53, bare-metal C):** reads the centroids on the interrupt, runs the advisor's classification (assignment + GESD outlier test) and tracking, and streams results over UART.

**Final state (December 2026, tag `demo-freeze`).** A laptop plays the advisor's star-field video (Run 9) full-screen over HDMI at 1920×1080p30. The board thresholds it, runs CCA in the PL, and classifies and tracks on the PS. A live viewer on the lab PC draws the board's labels and track IDs over the video. Every board centroid matched the source video pixel-exactly in the frames checked (`results/test_runs/run2.csv` against `scripts/golden/png_frame.py`; 10 frames, 116–123 objects each, 0 missing, 0 extra). Timing is met at 75 MHz (WNS +1.3 ns overall, +1.5 ns on the 75 MHz clock). Full results: [`docs/evaluation_results.md`](docs/evaluation_results.md).

- **Pipeline:** HDMI RX Subsystem (2 px/clk) → `threshold` (grey > 64) → `pix_2to1` (2 px/beat → 1 px/clk, start-of-frame gate) → `cca_top` → BRAM + interrupt → PS → UART telemetry.
- **Accuracy (run7, 12.4 min, 22,276 frames, 2.03 M spots):** TPR 0.975 / TNR 0.991 (per-frame mean; pooled with unknowns counted as objects, as in the MATLAB baseline's figures: 0.982 / 0.991). 95.9% of object observations get a track ID. The gap to MATLAB comes from the video's whole-pixel positions at 30 fps, not the code.
- **Cost:** `cca_top` uses 3.8% of LUTs and ~34 mW (Vivado estimate). The same centroiding in software takes 30.2 ms per frame on the A53 (91% of the frame).
- **Known limitation:** 7.3% of frames are dropped, in the busy first ~16 s of each video loop, when classify takes longer than a frame. None are dropped in steady state. A 12.4-minute soak and an HDMI replug both recovered without a restart.
- **Fallback build:** `create_project.tcl -tclargs pattern` swaps HDMI for the on-chip test pattern (3 static shapes + 1 moving square).

**Input:** one frame of the Run 9 video as the board receives it over HDMI. Every spot is a single pixel (enlarged to 5×5 here so it shows); stars and debris look identical.

![Input frame: Run 9 video, frame 154](results/figures/7_input_frame.png)

**Output:** the same frame as the board classified and tracked it (board frame 2279 of run7, redrawn from its telemetry by `scripts/render_run.py`). Gray dots are spots labelled stars; coloured boxes are debris with their track ID and a trail of recent positions. The top bar shows this frame against ground truth: 10 of 10 debris found, 0 false alarms.

![Output frame: board frame 2279, classified and tracked](results/figures/7_annotated_frame.png)

---

## Project materials

An index of the project's materials: code, documents, figures, data and references. It covers all branches. The tables below say which branch each item is on, where it isn't on every branch.

### Branches

| Branch | What's on it | State |
| --- | --- | --- |
| `main` | Everything: CCA RTL and its verification environment, HDMI front end (`scripts/bd/hdmi_hier.tcl`), threshold, 2:1 converter, integrated block design, PS application, scripted build flow | Default branch. The HDMI-to-centroids milestone was merged from `integrate` (Nov 2026) |

Earlier branches were merged and deleted: `centroiding` (CCA, PR #2), `pl_ps` (PS/PL integration and build flow, PR #4), `hdmi` (HDMI RX), `thresholding` (threshold block) and `integrate` (HDMI + centroiding in one block design). New work goes on a short-lived branch off `main`.

### Where things are, and who can access them

| What | Where | Access |
| --- | --- | --- |
| All code, specs, figures, report | GitHub [`AntonBold/OrbitalDebris`](https://github.com/AntonBold/OrbitalDebris), on the branches above | Repo is public |
| Datasets (advisor's simulation runs) | Advisor's public repo [`nnategh/orbital-debris`](https://github.com/nnategh/orbital-debris), folder [`assets/data/`](https://github.com/nnategh/orbital-debris/tree/master/assets/data) | Public |
| Ground truth exported from those datasets | `original_data/truth/` in this repo | Public |
| Presentation slides (milestone presentations) | Google Drive | Accessible by team members only |
| Lab machine (Vivado/Vitis 2025.2 + board) | `vivadoclinic` lab PC (the HDMI licence is node-locked to this PC) | Team |

### Code

| Directory | Contents | Language |
| --- | --- | --- |
| `src/hdl/` | Synthesizable RTL: video threshold (`threshold`), 2:1 pixel converter with start-of-frame gate (`pix_2to1`), CCA pipeline (`cca_top`, `cca_control`, `ccl_decision`, `label_decision_logic`, `translator_lut`, `fifo`, `feature_extract`), test pattern generator (`pattern_gen`), button debouncer (`sync_debouncer`), Verilog shells for the block design (`*_bd.v`), early toolchain checks (`blinky`, `comb_mux`, an empty `top`) | SystemVerilog / Verilog |
| `src/tb/` | Self-checking testbenches (see [Verifying the centroiding pipeline](#verifying-the-centroiding-pipeline-cca_top)) | SystemVerilog |
| `src/sw/` | PS application: BRAM reader, interrupt setup, HDMI RX bring-up (`hdmi/`), classifier, Hungarian assignment, tracker, UART telemetry, BRAM dump for debugging (`bram_debug.c`), software-only centroiding and its A53 benchmark (`sw_cca.c`, `sw_bench.c`), host unit tests (`test_*.c`) and the dataset test harness (`test_harness.c`) | C |
| `src/sw/vitis/` | Vitis app config: source list (`UserConfig.cmake`) and linker script (`lscript.ld`, 2 MB stack) | CMake / ld |
| `src/xdc/` | Pin constraints (Digilent Genesys ZU rev C XDC, HDMI pins enabled) | XDC |
| `src/bd/` | `hdmi_rx/hdmi_rx.bd`: Anthony's original HDMI RX design, kept for reference only. The block design is built from Tcl by `scripts/create_project.tcl` (`scripts/bd/integrate.tcl` + `*_hier.tcl`) | Vivado BD |
| `src/sim/` | QuestaSim/ModelSim run scripts | Tcl / sh |
| `scripts/` | Build flow (`create_project.tcl`, `generate_bitstream.tcl`, `create_vitis.py`, `build_app.py`, `run_board.tcl`), block design (`bd/integrate.tcl` top, `bd/hdmi_hier.tcl`, `bd/centroid_hier.tcl`; `bd/pl_ps.tcl` + `bd/pl_ps_zynq.tcl` legacy; `hdmi_rx_export.tcl`, Anthony's exported HDMI RX design; `save_bd.tcl`, exports a live block design to Tcl), simulation (`simulate.sh`, `filelists/`), regressions (`regress.sh`, `golden/`), screenshot-vs-board check (`golden/png_frame.py`), telemetry decoder (`telemetry_decode.py`), live/recorded annotated video (`render_run.py`), scoring against ground truth (`classify_check.py`, `board_track_check.py`, `track_check.py`), host replays (`classify_replay.c`, `track_replay.c`), classifier parameter sweep (`classify_sweep.py`), GESD check against MATLAB (`gesd_check.c`), software-centroiding benchmarks and checks (`sw_cca_frames.py`, `sw_cca_bench.c`, `sw_cca_check.py`, `pc_pipeline_bench.c`), result figures (`make_figures.py`, `make_baseline_figures.py`) | Tcl / Python / C / sh |
| `compression_scripts/` | Converts grayscale video to the 1-bit-per-pixel format, and plays it back (own README) | Python |
| `original_data/` | The advisor's datasets: videos, ground truth, fetch/export scripts (own README) | MP4 / CSV / MATLAB |
| `original_matlab/` | The advisor's MATLAB reference implementation of the classifier and tracker, copied from [`nnategh/orbital-debris`](https://github.com/nnategh/orbital-debris) | MATLAB |
| `boards/` | Digilent Genesys ZU board files, loaded by `create_project.tcl` | XML |

**Comments:** every file in `src/sw/`, `scripts/` and most of `src/tb/` starts with a header comment explaining what it does and how it's used. Specs are cross-referenced by section.

### Documents and writing

| Document | What it is |
| --- | --- |
| [`docs/spring26_report.md`](docs/spring26_report.md) | Spring 2026 progress report: architecture, MATLAB→C translation, test harness, validation results vs MATLAB |
| [`docs/hdmi-cca_interface.md`](docs/hdmi-cca_interface.md) | Threshold output → centroiding interface (v0.2): 16-bit, 2 px/beat AXI4-Stream, 1080p30 on 75 MHz, backpressure, frame timing |
| [`docs/pix_2to1_spec.md`](docs/pix_2to1_spec.md) | 2:1 pixel converter and start-of-frame gate: interface, behaviour, requirements, test plan |
| [`docs/pl-ps_interface_spec.md`](docs/pl-ps_interface_spec.md) | PL → PS handoff (v0.3): BRAM layout, word formats, interrupt protocol, reset, frame trigger, limits |
| [`docs/uart-telemetry.md`](docs/uart-telemetry.md) | Binary UART telemetry packet format (1500000 baud) and the decoder |
| [`docs/board-run.md`](docs/board-run.md) | How to build, program and run the board, from a clean clone to a live annotated run |
| [`docs/evaluation_results.md`](docs/evaluation_results.md) | Final results: accuracy, timing, FPGA cost, robustness, configuration comparison |
| `compression_scripts/README.md` | How to produce 1-bit-per-pixel test video |

### Figures

| Figure | What it shows | How it was made |
| --- | --- | --- |
| `docs/top_level_cca_architecture.jpg` | Top-level CCA hardware architecture | Diagram |
| `docs/feature_extract_top_bd.jpg` | Feature-extract module block diagram | Diagram |
| `results/figures/` | Result figures (frame budget, PS timing, frame drops, FPGA resources, power, accuracy, MATLAB-style confusion matrices) and the poster versions in `poster/` | `scripts/make_figures.py`, `scripts/make_baseline_figures.py` ([README](results/figures/README.md)) |
| `docs/golden_model_flow.svg` / `.png` | How the golden model checks the hardware: the same frame goes through the RTL and an independent flood-fill model, and the BRAM contents are compared | Hand-written SVG, rendered to PNG with `rsvg-convert` |

Simulation results are printed by the testbenches, not saved as figures. Waveforms go to `sim/build/dump.vcd` when requested (GTKWave).

### Data

| Dataset | Location | Description |
| --- | --- | --- |
| `SampleDataRun1`–`SampleDataRun10` (`.mat` + `.mp4` each) | [`original_data/`](original_data/README.md): videos and exported ground truth (`truth/*.csv.gz`) in the repo; raw `.mat` via `original_data/fetch_mat.sh`. Upstream: [`nnategh/orbital-debris/assets/data`](https://github.com/nnategh/orbital-debris/tree/master/assets/data) | Simulated star-field videos from NASA Marshall's Dynamic Star Field Simulator: 1920×1080, 60 fps, 60 s (3,600 frames), grayscale 0–1, ~110–135 spots and ~1–5 objects per frame, with ground-truth labels. Each run sets a different initial spacecraft angular velocity `w0`: Run1 original, Run2 no rotation, Run3 single X, Run4 single Z, Run5 faster Z, Run6 faster X, Run7 slow full, Run8 slow X, Run9 slow Z, Run10 faster full. The `.mat` files are read by `original_matlab/DataReader.m`. Runs 1, 5 and 10 are the ones used in `docs/spring26_report.md` §7. `SampleDataRun9_30fps.mp4` is every other frame of Run 9 (lossless), the video played to the board in the demo (`docs/board-run.md`) |
| Ground truth | `original_data/truth/SampleDataRun<N>.csv.gz` (all 10 runs), made by `original_data/export_truth.m` | Centroids exported from the `.mat` files as `frame,x,y,label`. Input to `src/sw/test_harness.c` (path set by `CSV_PATH` at the top of that file; gunzip first). Results in `docs/spring26_report.md` §7 |
| `compression_scripts/onebpp_vid/process_attempt1` | In repo | 1-bit-per-pixel test video, 15 frames of 1920×1080 |
| Golden-model vectors | Generated into `sim/build/vectors/` by each testbench run (not stored) | Random and directed frames plus expected centroids, reproducible from the printed seed |
| Board telemetry captures | `results/test_runs/` (`run1`, `run2`, `run4`–`run7`, `demo_test`; `run7.log` is run7's text output). Produced by `render_run.py --live … --csv` or `telemetry_decode.py --csv` | Per-frame centroids, labels and track IDs from the board. run7 is the main result |
| Vivado reports | `results/reports/` | Utilization, power and timing of the bitstream run7 used |
| PC software pipeline output | `results/pc_pipeline.csv.gz` | `pc_pipeline_bench.c` on `SampleDataRun9_30fps.mp4` |
| Golden frame checks | `results/golden/` | Early screenshots and golden centroids from HDMI bring-up |

### References

**Papers**
- **Classification and tracking algorithm:** the advisor's paper (unpublished manuscript; not in this repo, ask the advisor for a copy). The MATLAB code in `original_matlab/` is an unmodified copy of `main.m`, `Tracker.m` and `DataReader.m` from [`nnategh/orbital-debris`](https://github.com/nnategh/orbital-debris) (MIT License, © 2019 Yasin Zamani). The C classifier and tracker in `src/sw/` are translated from it.
- **CCA hardware:** Spagnolo, Perri & Corsonello, "An Efficient Hardware-Oriented Single-Pass Approach for Connected Component Analysis," *Sensors* 2019 (`docs/fpga-accelerator-paper.pdf`, open access).
- **Golden-model flood fill:** standard connected-component labeling by flood fill. See Rosenfeld & Pfaltz, "Sequential Operations in Digital Picture Processing," *J. ACM* 13(4), 1966.

**Third-party files**
- `original_matlab/`: MIT License, © 2019 Yasin Zamani (see above).
- `boards/` and `src/xdc/Genesys-ZU-5EV-D-Master.xdc`: Digilent.
- `src/sw/vitis/UserConfig.cmake` and `lscript.ld`: generated from AMD Vitis 2025.2 templates (MIT), then edited.
- The PS uses the AMD/Xilinx standalone BSP drivers (`xil_*`, `XScuGic`, `XIntc`, `XUartPs`).

**Use of AI tools:** AI coding assistants were used for parts of verification, software, scripts and documentation.

---

## Hardware & Tools

|        |                        |
| ------ | ---------------------- |
| Board  | Digilent Genesys ZU-5EV |
| SoC    | Zynq UltraScale+ XCZU5EV |
| Vivado | 2025.2                 |
| Vitis  | 2025.2                 |
| HDL    | SystemVerilog (Verilog shells for the block design) |
| Simulation | Verilator 5 (QuestaSim optional) |

---

## Building and running on the board

Step-by-step instructions (build, HDMI source laptop, live viewer, programming, scoring a run, troubleshooting) are in [`docs/board-run.md`](docs/board-run.md). In short, from the repo root with Vivado/Vitis 2025.2 on `PATH`:

```bash
vivado -mode batch -source scripts/create_project.tcl -log create.log -nojournal      # -tclargs pattern: test pattern instead of HDMI
vivado -mode batch -source scripts/generate_bitstream.tcl -log build/bit.log -nojournal -tclargs $(nproc)
vitis -s scripts/create_vitis.py                                                       # after editing src/sw only: scripts/build_app.py
python3 scripts/render_run.py --live /dev/ttyUSB1 --scale 0.5 --csv results/run.csv  # terminal 1
xsdb scripts/run_board.tcl                                                             # terminal 2
```

`build/` and `vitis/` are generated and gitignored. `run_board.tcl` doesn't use Vitis's Run button, which hangs on this board.

**Pattern build:** with `FREE_RUN 1` in `src/sw/main.c`, the PS starts the test pattern itself through an AXI GPIO. With `FREE_RUN 0`, press BTN2 for each frame.

---

## Contributing

### Where to put your files

| File type                    | Location                           |
| ---------------------------- | ---------------------------------- |
| SystemVerilog / Verilog RTL  | `src/hdl/`                         |
| Constraint files (`.xdc`)    | `src/xdc/`                         |
| IP cores                     | `src/ip/` (`.xci` descriptor only; none needed so far) |
| Block design                 | `scripts/bd/` (Tcl)                |
| Testbenches                  | `src/tb/` + a file list in `scripts/filelists/` |
| ARM application code         | `src/sw/` (headers in `src/sw/include/`) |
| Vitis app config             | `src/sw/vitis/`                    |
| Docs, diagrams, specs        | `docs/`                            |

Never put files in `build/` or `vitis/`. Both are generated and gitignored.

### Daily workflow

Always pull before starting work:
```bash
git pull
```

When you're done:
```bash
git add src/hdl/your_file.sv      # add specific files, not git add .
git commit -m "brief description of what you changed"
git push
```

Before pushing, check that nothing unintended is staged with `git status`. Never commit `build/`, `vitis/`, `*.elf`, `*.bit`, `*.log` or `*.jou` (the `.gitignore` handles these). If a push is rejected because the remote is ahead, run `git pull --rebase` and push again. Don't force push. If there's a conflict you can't sort out, message the group.

---

## Verifying the centroiding pipeline (cca_top)

Simulation uses Verilator (`./simulate <testbench> [+plusargs]`). The `cca_*_tb`
testbenches are self-checking: each frame is compared against an independent
golden model (`scripts/golden/cca_golden.py`, a plain 4-connected flood fill,
not the hardware's algorithm). The testbench reads the BRAM the way the PS
does, per `docs/pl-ps_interface_spec.md`.

| Command | What it runs | Time |
| --- | --- | --- |
| `scripts/regress.sh smoke` | golden self-test, `cca_top_tb`, directed suite, 30 random frames | ~20 s |
| `scripts/regress.sh full [seed]` | smoke + label-capacity suite + 5 × 300 random frames + 1920×1080 frames + checker self-tests | ~1 min |
| `scripts/regress.sh selftest` | injects a fault for each checker and confirms it fires | ~15 s |
| `./simulate cca_random_tb +seed=N +n=300` | reproduce one random run (the seed is printed by every run) | |
| `./simulate cca_directed_tb +dump_test=12 +dump_scope=decision` | VCD of one test and one scope only (`sim/build/dump.vcd`) | |
| `src/sim/questa_run.sh cca_directed_tb` | the same testbench under QuestaSim | |

Testbenches (all share `src/tb/cca_env_tb.sv`):

- `cca_directed_tb` (64×48): edge cases, merge shapes, BRAM/TL capacity,
  tvalid gaps, frame-timing limits, reset injection, frame-number limit, and
  malformed framing.
- `cca_wide_tb` (256×64): 1022/1023/1024/1100 labels per frame.
- `cca_random_tb` (64×48): constrained-random frames, gaps and resets.
- `cca_full_tb` (1920×1080): a few full-resolution frames.
- `cca_top_tb`: the original `pattern_gen` smoke test.

Each test prints `PASS`/`FAIL`. Known issues and accepted limitations print
`XFAIL`. Out-of-contract stimulus prints `INFO` (reported, never judged). The
run exits nonzero on any `FAIL`, or on an `XPASS` (an expected-fail test that
passed: update its tag). Run-end sections list every checker count and a
coverage table, which flags any class that was never hit.

To shrink a failing frame to a minimal repro:
`scripts/golden/minimize.py --binary sim/build/sim_cca_random_tb --vectors sim/build/vectors/cca_random.txt --test <name>`.

**Out-of-contract framing** (observed in `cca_directed_tb`). Frame boundaries
come from counting `tlast`; `tuser` only resets the row/column counters. A
frame without exactly HEIGHT lines leaves line-buffer, TL and feature-table
state behind, and that state corrupts the following frame. A reset recovers.

| Stimulus | Observed |
| --- | --- |
| missing `tlast` / short frame | no interrupt; the next frame reports the leftover objects too |
| extra `tlast` / long frame | interrupt on schedule; the following frame is corrupted |
| missing `tuser` | that frame is corrupted (first-pixel handling relies on it); the next frame is fine |
| short / long line | that frame is corrupted; the next frame is fine |

---

## Team

- Adam Welsh - MPSoC Infrastructure Development, Centroiding Algorithm HDL Implementation

- Anthony Bolda - Video Data Infrastructure Development

---

## Acknowledgments

- **Dr. Neda Nategh** (University of Utah), project advisor, and **Yasin Zamani**, for the detection and tracking algorithm, its MATLAB implementation and the simulated datasets.
- **NASA Marshall Space Flight Center (MSFC)**, for the Dynamic Star Field Simulator data and guidance.
- **Jon Davies**, **Lemon Scott** and the **Vision Computation Lab**, for their guidance and support.
