# Demo Plan

Demo: 2026-12-11. Freeze: Dec 4 (tag `demo-freeze`, demo-blocking fixes only). Results: [`evaluation_results.md`](evaluation_results.md).

## Layout

| Left: source laptop | Middle: Genesys ZU | Right: lab PC |
| --- | --- | --- |
| Plays `SampleDataRun9_30fps.mp4` full screen on its own screen and on HDMI out | HDMI in → PL centroiding → PS classify + track → UART | Live annotated video (`render_run.py --live`) |

## Setup (about 15 min)

1. **Left:** HDMI to the board's RX port. Extended display (the run7 setup): board display at exactly 1920×1080, 30 Hz, no HiDPI scaling. Two mpv windows:
   - board: `mpv --fs --fs-screen=1 --screen=1 --video-unscaled=yes --video-sync=display-resample --no-osc --osd-level=0 --cursor-autohide=always --loop original_data/video/SampleDataRun9_30fps.mp4`
   - laptop: the same with `0` for both screen numbers and no `--video-unscaled=yes`

   (if the board copy plays on the laptop's own screen, swap the screen numbers)
2. **Middle:** JTAG boot mode, power on, USB to the lab PC.
3. **Right:** start the viewer first:
   `python3 scripts/render_run.py --live /dev/ttyUSB1 --scale 0.5 --fullscreen --csv results/demo.csv`
4. **Right, second terminal:** `xsdb scripts/run_board.tcl`
5. **Check:** boxes and track numbers appear within a few seconds.

## Talking points

- The PL does centroiding at line rate: 3.8% of LUTs, about 34 mW. The same work in software takes 30 ms per frame on the A53.
- Accuracy is close to the MATLAB baseline: 98.2% of debris found, 99.1% of stars rejected (poster Fig. 3; MATLAB scores 100%). The gap comes from the whole-pixel 30 fps input.
- **Known issue:** the right-hand window stutters in the first ~16 s of each loop. That's classify time (7% of frames dropped).

## Fallbacks

| Problem | Action |
| --- | --- |
| No picture / RX won't lock | Replug HDMI. Then rerun `run_board.tcl` |
| Board or JTAG dead | Play the backup video |
| Lab PC down | Backup video from a laptop |

## Before Dec 11

- [x] Run one pass on the demo setup with the live viewer and run `classify_check.py` on the CSV. It should match run7: done 2026-12-01 (`results/test_runs/demo_test.csv.gz`), TPR 0.974 / TNR 0.991, viewer drew 9,342 of 9,343 frames, 0 CRC errors
- [ ] On the lab PC: `which mpv`, if missing, `sudo apt install mpv`
- [ ] Make the backup video: `render_run.py results/test_runs/run7.csv.gz -o results/video/demo_backup.mp4 --truth original_data/truth/SampleDataRun9.csv.gz --frames FIRST LAST` (one loop, about 1,600 board frames). Put a copy on two laptops
- [ ] Three rehearsals: one run by the teammate, one on the backup video
- [ ] Presentation draft to the advisor before rehearsal 3
