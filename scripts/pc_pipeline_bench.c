// pc_pipeline_bench.c -- the whole pipeline in software on this machine:
// binarize + CCA (src/sw/sw_cca.c), then classify + track exactly as
// src/sw/main.c runs them. Times each stage per frame and writes the same
// CSV as telemetry_decode.py, so classify_check.py can score it.
//
//   cc -O2 -Isrc/sw/include scripts/pc_pipeline_bench.c src/sw/sw_cca.c src/sw/classify.c \
//      src/sw/hungarian.c src/sw/cost_matrix.c src/sw/geometry.c src/sw/track.c -lm -o build/pc_pipeline_bench
//   ffmpeg -loglevel error -i original_data/video/SampleDataRun9_30fps.mp4 -f rawvideo -pix_fmt rgb24 - \
//      | build/pc_pipeline_bench results/pc_pipeline.csv
//
// stdin: raw 1920x1080 RGB24 frames. Timing excludes reading the frame.

#define _POSIX_C_SOURCE 199309L
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include "centroid.h"
#include "classify.h"
#include "track.h"
#include "sw_cca.h"

#define W 1920
#define H 1080
#define WINDOW 300      // frames per window, as main.c's TIMING_WINDOW
#define MAX_FRAMES_IN 20000

enum { S_BIN, S_CCA, S_CLASSIFY, S_TRACK, S_TOTAL, S_N };
static const char *names[S_N] = { "binarize", "cca", "classify", "track", "total" };
static double *t_ms[S_N];

static const ClassifierConfig config = {
    .unmatched_cost = UNMATCHED_COST, .max_num_objects = MAX_OBJECTS, .delta = DELTA,
    .use_translation_magnitude = 1, .use_translation_angle = 1,
    .use_rotation_center = 1, .use_rotation_angle = 0,
};

static uint8_t rgb[W * H * 3], bin[W * H];
static SwBlob blobs[SW_MAX_LABELS];
static ClassifiedFrame memory[MEMORY_LEN], current;
static int memory_count;
static CentroidFrame frame;
static TrackerState tracker;
static int32_t tags[MAX_CENTROIDS];

static double now_ms(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1e3 + t.tv_nsec / 1e6;
}

static int cmp(const void *a, const void *b)
{
    double x = *(const double *)a, y = *(const double *)b;
    return (x > y) - (x < y);
}

int main(int argc, char **argv)
{
    if (argc < 2) {
        fprintf(stderr, "usage: ffmpeg ... -f rawvideo -pix_fmt rgb24 - | %s out.csv\n", argv[0]);
        return 2;
    }
    FILE *csv = fopen(argv[1], "w");
    if (!csv) { perror(argv[1]); return 1; }
    for (int s = 0; s < S_N; s++)
        t_ms[s] = malloc(sizeof(double) * MAX_FRAMES_IN);

    int n = 0, capped = 0;
    while (n < MAX_FRAMES_IN && fread(rgb, 1, sizeof rgb, stdin) == sizeof rgb) {
        double t0 = now_ms();
        sw_binarize(rgb, bin, W, H);
        double t1 = now_ms();
        int nb = sw_cca(bin, W, H, blobs, SW_MAX_LABELS);
        // the PL's BRAM slot holds 256 centroids; keep the same cap
        frame.count = nb > MAX_CENTROIDS ? MAX_CENTROIDS : nb;
        capped += nb > MAX_CENTROIDS;
        frame.frame_number = (uint32_t)n;
        for (int k = 0; k < frame.count; k++) {
            frame.centroids[k].x = (double)blobs[k].x_sum / blobs[k].area;
            frame.centroids[k].y = (double)blobs[k].y_sum / blobs[k].area;
            frame.centroids[k].area = (uint16_t)blobs[k].area;
        }
        double t2 = now_ms();
        classifyFrame(memory, memory_count, &frame, &config, &current);
        double t3 = now_ms();
        trackStep(&tracker, &current, &config);
        trackTagsBySpot(&current.labels, &tracker.current, tags);
        double t4 = now_ms();

        if (memory_count < MEMORY_LEN) {
            memory[memory_count++] = current;
        } else {
            for (int i = 0; i < MEMORY_LEN - 1; i++)
                memory[i] = memory[i + 1];
            memory[MEMORY_LEN - 1] = current;
        }
        for (int k = 0; k < current.frame.count; k++)
            fprintf(csv, "%d,%.5f,%.5f,%d,%d\n", n, current.frame.centroids[k].x,
                    current.frame.centroids[k].y, current.labels.labels[k], tags[k]);

        t_ms[S_BIN][n] = t1 - t0;
        t_ms[S_CCA][n] = t2 - t1;
        t_ms[S_CLASSIFY][n] = t3 - t2;
        t_ms[S_TRACK][n] = t4 - t3;
        t_ms[S_TOTAL][n] = t4 - t0;
        n++;
    }
    fclose(csv);

    printf("%d frames (%d over %d centroids, capped), ms per frame:\n", n, capped, MAX_CENTROIDS);
    printf("  %-9s %8s %8s %8s %8s %8s %10s %10s\n", "stage", "min", "median", "mean", "p99", "max",
           "best win", "worst win");
    double *sorted = malloc(sizeof(double) * n);
    for (int s = 0; s < S_N; s++) {
        double sum = 0, best = 1e18, worst = 0;
        for (int i = 0; i < n; i++) {
            sorted[i] = t_ms[s][i];
            sum += t_ms[s][i];
        }
        // mean over consecutive WINDOW-frame windows, as the board's timing lines
        for (int w0 = 0; w0 + WINDOW <= n; w0 += WINDOW) {
            double ws = 0;
            for (int i = w0; i < w0 + WINDOW; i++)
                ws += t_ms[s][i];
            ws /= WINDOW;
            if (ws < best) best = ws;
            if (ws > worst) worst = ws;
        }
        qsort(sorted, n, sizeof(double), cmp);
        printf("  %-9s %8.3f %8.3f %8.3f %8.3f %8.3f %10.3f %10.3f\n", names[s], sorted[0], sorted[n / 2],
               sum / n, sorted[(int)(n * 0.99)], sorted[n - 1], best, worst);
    }
    int over = 0;
    for (int i = 0; i < n; i++)
        over += t_ms[S_TOTAL][i] > 1000.0 / 30;
    printf("frames over the 33.3 ms budget: %d (%.1f%%)\n", over, 100.0 * over / n);
    return 0;
}
