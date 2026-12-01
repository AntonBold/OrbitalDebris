# Demo Plan

Demo: 2026-12-11. Freeze: Dec 4 (tag `demo-freeze`, demo-blocking fixes only). Results: [`evaluation_results.md`](evaluation_results.md).

## Layout

| Left: source laptop | Middle: Genesys ZU | Right: lab PC |
| --- | --- | --- |
| Plays `SampleDataRun9.mp4` full screen, mirrored to HDMI out | HDMI in → PL centroiding → PS classify + track → UART | Live annotated video (`render_run.py --live`) |

## Setup (about 15 min)

1. **Left:** HDMI to the board's RX port. Board display at exactly 1920×1080, 30 Hz, no HiDPI scaling. Mirror the display. Run:
   `mpv --fs --fs-screen=1 --screen=1 --video-unscaled=yes --no-osc --osd-level=0 --cursor-autohide=always --loop SampleDataRun9.mp4`
   (if it plays on the laptop's own screen, swap `1` for `0`). If mirroring breaks the check below, use extended mode (the run7 setup) and play a second copy on the laptop screen.
2. **Middle:** JTAG boot mode, power on, USB to the lab PC.
3. **Right:** start the viewer first:
   `python3 scripts/render_run.py --live /dev/ttyUSB1 --scale 0.5 --fullscreen --csv results/demo.csv`
4. **Right, second terminal:** `xsdb scripts/run_board.tcl`
5. **Check:** boxes and track numbers appear within a few seconds.

## Talking points

- The PL does centroiding at line rate: 3.8% of LUTs, about 34 mW. The same work in software takes 30 ms per frame on the A53.
- Accuracy matches the MATLAB baseline: TPR 0.975, TNR 0.991. The gap comes from the whole-pixel 30 fps input.
- **Known issue:** the right-hand window stutters in the first ~16 s of each loop. That's classify time (7% of frames dropped).

## Fallbacks

| Problem | Action |
| --- | --- |
| No picture / RX won't lock | Replug HDMI. Then rerun `run_board.tcl` |
| Board or JTAG dead | Play the backup video |
| Lab PC down | Backup video from a laptop |

## Before Dec 11

- [ ] Run one pass on the demo setup and run `classify_check.py` on `demo.csv`. It should match run7; if it doesn't, mirroring is changing the pixels
- [ ] On the lab PC: `which mpv`, if missing, `sudo apt install mpv`
- [ ] Make the backup video: `render_run.py results/run7.csv.gz -o results/demo_backup.mp4 --truth …` (one loop). Put a copy on two laptops
- [ ] Three rehearsals: one run by the teammate, one on the backup video
- [ ] Presentation draft to the advisor before rehearsal 3
