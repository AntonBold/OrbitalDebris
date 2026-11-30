#include "sw_cca.h"

// One raster pass, like the PL: each foreground pixel looks at its north and
// west neighbours only (4-connectivity), so two rows of labels are enough.
// Sums are kept per provisional label; when north and west carry different
// labels the two sets are joined (union-find, the smaller label becomes the
// root). After the pass every label's sums are added to its root. The root is
// the set's smallest label, i.e. the one given at the blob's first pixel in
// raster order, so blobs come out in that order.

static uint32_t parent[SW_MAX_LABELS];
static SwBlob   stats[SW_MAX_LABELS];
static int      out_index[SW_MAX_LABELS];
static uint32_t rows[2][SW_MAX_W];      // labels of the previous and current row (0 = background)

void sw_binarize(const uint8_t *rgb, uint8_t *bin, int w, int h)
{
    // grey = round(0.2989 R + 0.5870 G + 0.1140 B) > SW_THR, in integers
    const uint32_t lim = SW_THR * 10000u + 5000u;
    int n = w * h;
    for (int i = 0; i < n; i++) {
        const uint8_t *p = rgb + 3 * i;
        uint32_t s = 2989u * p[0] + 5870u * p[1] + 1140u * p[2];
        bin[i] = s >= lim;
    }
}

static uint32_t find(uint32_t a)
{
    while (parent[a] != a) {
        parent[a] = parent[parent[a]];      // path halving
        a = parent[a];
    }
    return a;
}

int sw_cca(const uint8_t *bin, int w, int h, SwBlob *out, int max_out)
{
    uint32_t next = 1;                      // label 0 is background
    uint32_t *above = rows[0], *cur = rows[1];

    for (int x = 0; x < w; x++)
        above[x] = 0;

    for (int y = 0; y < h; y++) {
        const uint8_t *row = bin + y * w;
        uint32_t west = 0;
        for (int x = 0; x < w; x++) {
            if (!row[x]) {
                cur[x] = west = 0;
                continue;
            }
            uint32_t north = above[x];
            uint32_t l;
            if (north && west) {
                l = find(north);
                uint32_t lw = find(west);
                if (lw != l) {
                    if (lw < l) { uint32_t t = l; l = lw; lw = t; }
                    parent[lw] = l;
                }
            } else if (north || west) {
                l = north ? north : west;
            } else {
                if (next == SW_MAX_LABELS)
                    return -1;
                l = next++;
                parent[l] = l;
                stats[l].x_sum = stats[l].y_sum = 0;
                stats[l].area = 0;
            }
            stats[l].x_sum += (uint64_t)x;
            stats[l].y_sum += (uint64_t)y;
            stats[l].area++;
            cur[x] = west = l;
        }
        uint32_t *t = above; above = cur; cur = t;
    }

    // Labels are given in raster order and every root is the smallest label
    // of its set, so a root is always seen before the labels that join it.
    int n = 0;
    for (uint32_t l = 1; l < next; l++) {
        uint32_t r = find(l);
        if (r == l) {
            out_index[l] = n;
            if (n < max_out)
                out[n] = stats[l];
            n++;
        } else if (out_index[r] < max_out) {
            SwBlob *b = &out[out_index[r]];
            b->x_sum += stats[l].x_sum;
            b->y_sum += stats[l].y_sum;
            b->area  += stats[l].area;
        }
    }
    return n;
}
