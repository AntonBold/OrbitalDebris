# Running the Board

How to go from a clean clone to a live annotated run. Everything runs on the lab PC (`vivadoclinic`, where the HDMI licence is node-locked), except step 2, which runs on the source laptop. Run commands from the repo root. Demo layout and fallbacks: [`demo-plan.md`](demo-plan.md).

## 1. Build (once, or after a change)

Vivado/Vitis 2025.2 must be on `PATH`. Outputs go to `build/` and `vitis/`, which are gitignored.

```bash
vivado -mode batch -source scripts/create_project.tcl -log create.log -nojournal
vivado -mode batch -source scripts/generate_bitstream.tcl -log build/bit.log -nojournal -tclargs $(nproc)
vitis -s scripts/create_vitis.py          # after editing src/sw only: vitis -s scripts/build_app.py
```

`generate_bitstream.tcl` prints the WNS at the end. It should be ≥ 0.

## 2. HDMI source (laptop)

1. Connect HDMI from the laptop to the board's HDMI **RX** port.
2. Display settings: extended (not mirrored). Set the board's display to exactly **1920×1080, 30 Hz, no HiDPI scaling**. Objects are single pixels, so any scaling destroys them.
3. Open the laptop copy first, then the board copy (opening windows while the board is running disturbs its input for about a second):

```bash
# laptop screen (for the audience)
mpv --fs --fs-screen=0 --screen=0 --no-osc --osd-level=0 --cursor-autohide=always --loop original_data/video/SampleDataRun9_30fps.mp4
# board (must be 1:1)
mpv --fs --fs-screen=1 --screen=1 --video-unscaled=yes --video-sync=display-resample --no-osc --osd-level=0 --cursor-autohide=always --loop original_data/video/SampleDataRun9_30fps.mp4
```

If the board's copy plays on the laptop's screen, swap the screen numbers.

Use the 30 fps file (every other frame of `SampleDataRun9.mp4`, lossless, frames identical). With the 60 fps original, mpv's conversion to the 30 Hz output is uneven: the board sees the video advance 0–6 frames per frame instead of 2, so the objects jump. To remake it:

```bash
ffmpeg -i original_data/video/SampleDataRun9.mp4 -vf "select='not(mod(n\,2))',setpts=N/(30*TB)" -r 30 \
    -c:v libx264 -qp 0 -preset veryslow -pix_fmt yuv420p original_data/video/SampleDataRun9_30fps.mp4
```

## 3. Board

1. Boot-mode switches set to **JTAG**.
2. USB (JTAG/UART) to the lab PC. Power on.
3. Check that the UART is there: `ls /dev/ttyUSB*` (normally `/dev/ttyUSB1`).
4. Close Vitis if it's open, because its debug session holds the JTAG cable.

## 4. Start the live viewer (lab PC, terminal 1)

Start it **before** programming, so it catches the startup lines:

```bash
python3 scripts/render_run.py --live /dev/ttyUSB1 --scale 0.5 --fullscreen --csv results/run.csv
```

Needs `mpv` (`sudo apt install mpv`). If you only want text and no video, use `python3 scripts/telemetry_decode.py /dev/ttyUSB1 --csv results/run.csv` instead.

## 5. Program and run (lab PC, terminal 2)

```bash
xsdb scripts/run_board.tcl
```

It runs `psu_init`, checks DDR, programs the bitstream, loads the app and starts it. Terminal 1 should show:

- `debris_app: timer … Hz, counting` (about 30 MHz), `interrupt init ok`, `telemetry at 1500000 baud`
- the HDMI RX starting up, then boxes and track numbers in the window within a few seconds

## 6. Stop and check

1. Ctrl-C in terminal 1, or close the window. It prints `frames received / drawn / CRC errors`. CRC errors should be 0.
2. Score the run:

```bash
python3 scripts/classify_check.py results/run.csv original_data/truth/SampleDataRun9.csv.gz --no-replay
```

The result should match run7: TPR ≈ 0.975, TNR ≈ 0.991.

3. Before committing, gzip the CSV (`gzip results/run.csv`). They run to about 6 MB a minute.

## If something's wrong

| Symptom | Fix |
| --- | --- |
| `xsdb`: no targets / JTAG busy | Close Vitis, replug the USB, power-cycle the board |
| `DDR check failed` | Power-cycle the board and rerun |
| No boxes, frames stuck | Check the laptop is outputting 1080p30. Replug HDMI (the board recovers without a restart) |
| Accuracy far below run7 | The board's copy is being scaled: check `--video-unscaled=yes` and the display settings |
| `Permission denied` on `/dev/ttyUSB1` | `sudo usermod -aG dialout $USER`, then log out and back in |
