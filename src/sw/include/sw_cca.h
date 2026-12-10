#ifndef SW_CCA_H
#define SW_CCA_H

// Software-only centroiding: what the PL's threshold + cca_top do, in C on a
// CPU (docs/evaluation_results.md, section 4). Used to time the software
// alternative against the PL, on the A53 (sw_bench.c) and on a laptop
// (scripts/sw_cca_bench.c). Not part of the frame path.

#include <stdint.h>

#define SW_THR        64        // grey > 64, as threshold_0 in scripts/bd/integrate.tcl
#define SW_MAX_W      1920
#define SW_MAX_LABELS 65536     // provisional labels per frame

typedef struct {
    uint64_t x_sum, y_sum;      // 0-based pixel coordinates, as the PL
    uint32_t area;
} SwBlob;

// RGB (3 bytes per pixel, R G B) -> 1 byte per pixel, 1 = foreground.
// grey as MATLAB rgb2gray, compared like src/hdl/threshold.sv.
void sw_binarize(const uint8_t *rgb, uint8_t *bin, int w, int h);

// 4-connected components of bin, one raster pass with union-find. Writes up
// to max_out blobs in raster order of each blob's first pixel (the order the
// golden model uses). Returns the number of blobs, or -1 if the frame needs
// more than SW_MAX_LABELS labels.
int sw_cca(const uint8_t *bin, int w, int h, SwBlob *out, int max_out);

// Board only (sw_bench.c): time the above on frames that run_board.tcl
// loaded into DDR; does nothing if none were loaded.
void sw_bench_run(void);

#endif
