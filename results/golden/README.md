# Golden frame checks

Early HDMI bring-up check (commit 055e776): screenshots of `SampleDataRun9.mp4` at 5 s and 20 s, and the golden centroids for the 5 s frame (`x,y,area`), made with `scripts/golden/png_frame.py frame_5s.png --thr 64 --out golden_5s.csv`. Board centroids (`results/test_runs/run1.csv`, `run2.csv`) matched them pixel-exactly.
