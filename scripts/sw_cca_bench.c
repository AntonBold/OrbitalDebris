// sw_cca_bench.c -- time the software-only centroiding (src/sw/sw_cca.c) on
// this machine (docs/evaluation_results.md, section 4). The A53 version of the
// same benchmark is src/sw/sw_bench.c.
//
//   cc -O2 -Isrc/sw/include scripts/sw_cca_bench.c src/sw/sw_cca.c -o build/sw_cca_bench
//   build/sw_cca_bench results/sw_frames.bin [reps]       timing per frame
//   build/sw_cca_bench results/sw_frames.bin 1 --dump     centroids, for scripts/sw_cca_check.py
//
// frames file (scripts/sw_cca_frames.py): "SWCC", count, width, height
// (uint32 little-endian), then count RGB frames.

#define _POSIX_C_SOURCE 199309L
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "sw_cca.h"

#define MAX_BLOBS SW_MAX_LABELS

static double now_ms(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1e3 + t.tv_nsec / 1e6;
}

int main(int argc, char **argv)
{
    if (argc < 2) {
        fprintf(stderr, "usage: %s frames.bin [reps] [--dump]\n", argv[0]);
        return 2;
    }
    int reps = argc > 2 ? atoi(argv[2]) : 20;
    int dump = argc > 3 && strcmp(argv[3], "--dump") == 0;

    FILE *f = fopen(argv[1], "rb");
    if (!f) { perror(argv[1]); return 1; }
    char magic[4];
    uint32_t hdr[3];
    if (fread(magic, 1, 4, f) != 4 || memcmp(magic, "SWCC", 4) || fread(hdr, 4, 3, f) != 3) {
        fprintf(stderr, "%s: not a frames file\n", argv[1]);
        return 1;
    }
    int count = hdr[0], w = hdr[1], h = hdr[2];
    if (w > SW_MAX_W) { fprintf(stderr, "width %d > %d\n", w, SW_MAX_W); return 1; }
    size_t frame_bytes = (size_t)w * h * 3;
    uint8_t *rgb = malloc(frame_bytes * count);
    uint8_t *bin = malloc((size_t)w * h);
    static SwBlob blobs[MAX_BLOBS];
    if (fread(rgb, 1, frame_bytes * count, f) != frame_bytes * count) {
        fprintf(stderr, "%s: short file\n", argv[1]);
        return 1;
    }
    fclose(f);

    double bin_min = 1e9, bin_max = 0, bin_sum = 0;
    double cca_min = 1e9, cca_max = 0, cca_sum = 0;
    double tot_min = 1e9, tot_max = 0;
    for (int i = 0; i < count; i++) {
        int n = 0;
        for (int r = 0; r < reps; r++) {
            double t0 = now_ms();
            sw_binarize(rgb + i * frame_bytes, bin, w, h);
            double t1 = now_ms();
            n = sw_cca(bin, w, h, blobs, MAX_BLOBS);
            double t2 = now_ms();
            double b = t1 - t0, c = t2 - t1;
            bin_sum += b; cca_sum += c;
            if (b < bin_min) bin_min = b;
            if (b > bin_max) bin_max = b;
            if (c < cca_min) cca_min = c;
            if (c > cca_max) cca_max = c;
            if (b + c < tot_min) tot_min = b + c;
            if (b + c > tot_max) tot_max = b + c;
        }
        if (dump) {
            for (int k = 0; k < n && k < MAX_BLOBS; k++)
                printf("%d,%llu,%llu,%u\n", i, (unsigned long long)blobs[k].x_sum,
                       (unsigned long long)blobs[k].y_sum, blobs[k].area);
        } else {
            printf("frame %d: %d blobs\n", i, n);
        }
    }
    if (!dump) {
        int runs = count * reps;
        printf("%d frames x %d reps, %dx%d, ms min/mean/max:\n", count, reps, w, h);
        printf("  binarize %.3f/%.3f/%.3f\n", bin_min, bin_sum / runs, bin_max);
        printf("  cca      %.3f/%.3f/%.3f\n", cca_min, cca_sum / runs, cca_max);
        printf("  total    %.3f/%.3f/%.3f\n", tot_min, (bin_sum + cca_sum) / runs, tot_max);
    }
    return 0;
}
