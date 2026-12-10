// Software-only centroiding benchmark on the A53 (docs/evaluation_results.md,
// section 4): the time the PS would need per frame to do what the PL does.
//
// Frames come from scripts/sw_cca_frames.py; `xsdb scripts/run_board.tcl
// <frames file>` loads them into DDR at SW_FRAMES_ADDR before starting the
// app. main() calls sw_bench_run() at startup: with no frames there it does
// nothing, otherwise it times each frame SW_BENCH_REPS times, prints one text
// line per frame and a summary (min/mean/max in us), clears the marker so a
// later run without frames skips it, and returns to the normal app.

#include <stdint.h>
#include "sw_cca.h"
#include "xil_printf.h"
#include "xil_cache.h"
#include "ps_timer.h"

#define SW_FRAMES_ADDR 0x10000000u      // 256 MB into DDR, far above the app
#define SW_MAGIC       0x43435753u      // "SWCC" little-endian
#define SW_MAX_H       1080
#define SW_MAX_FRAMES  16
#define SW_BENCH_REPS  10
#define SW_MAX_BLOBS   1024

static uint8_t bin[SW_MAX_W * SW_MAX_H];
static SwBlob  blobs[SW_MAX_BLOBS];

void sw_bench_run(void)
{
    volatile uint32_t *hdr = (volatile uint32_t *)SW_FRAMES_ADDR;
    if (hdr[0] != SW_MAGIC)
        return;
    int count = (int)hdr[1], w = (int)hdr[2], h = (int)hdr[3];
    if (count < 1 || count > SW_MAX_FRAMES || w < 1 || w > SW_MAX_W || h < 1 || h > SW_MAX_H) {
        xil_printf("sw_bench: bad frames header (count %d, %dx%d)\r\n", count, w, h);
        return;
    }
    const uint8_t *frames = (const uint8_t *)(uintptr_t)(SW_FRAMES_ADDR + 16);
    uint32_t frame_bytes = (uint32_t)w * h * 3;

    xil_printf("sw_bench: %d frames %dx%d, %d reps each\r\n", count, w, h, SW_BENCH_REPS);
    uint64_t bin_min = ~0ull, bin_max = 0, bin_sum = 0;
    uint64_t cca_min = ~0ull, cca_max = 0, cca_sum = 0;
    uint64_t tot_min = ~0ull, tot_max = 0;
    for (int i = 0; i < count; i++) {
        int n = 0;
        for (int r = 0; r < SW_BENCH_REPS; r++) {
            uint64_t t0, t1, t2;
            t0 = ps_timer_now();
            sw_binarize(frames + i * frame_bytes, bin, w, h);
            t1 = ps_timer_now();
            n = sw_cca(bin, w, h, blobs, SW_MAX_BLOBS);
            t2 = ps_timer_now();
            uint64_t b = t1 - t0, c = t2 - t1;
            bin_sum += b;
            cca_sum += c;
            if (b < bin_min) bin_min = b;
            if (b > bin_max) bin_max = b;
            if (c < cca_min) cca_min = c;
            if (c > cca_max) cca_max = c;
            if (b + c < tot_min) tot_min = b + c;
            if (b + c > tot_max) tot_max = b + c;
        }
        xil_printf("sw_bench: frame %d: %d blobs\r\n", i, n);
    }
    int runs = count * SW_BENCH_REPS;
    xil_printf("sw_bench: us min/mean/max: binarize %d/%d/%d cca %d/%d/%d total %d/%d/%d\r\n",
               ps_timer_us(bin_min), ps_timer_us(bin_sum / runs), ps_timer_us(bin_max),
               ps_timer_us(cca_min), ps_timer_us(cca_sum / runs), ps_timer_us(cca_max),
               ps_timer_us(tot_min), ps_timer_us((bin_sum + cca_sum) / runs), ps_timer_us(tot_max));

    hdr[0] = 0;
    Xil_DCacheFlushRange((UINTPTR)SW_FRAMES_ADDR, 64);
}
