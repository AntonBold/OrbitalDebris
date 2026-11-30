#include <stdio.h>
#include "centroid.h"
#include "bram_io.h"
#include "classify.h"
#include "track.h"
#include "interrupt.h"
#include "bram_debug.h"
#include "telemetry.h"
#include "sw_cca.h"
#include "xil_printf.h"
#include "xil_io.h"
#include "xparameters.h"
#include "ps_timer.h"
#include "hdmi/hdmi_rx.h"

// Each classified frame goes out as a binary telemetry packet on UART0 at
// 1500000 baud (docs/uart-telemetry.md; decode with scripts/telemetry_decode.py).
// Frames are read on the interrupt; if interrupt_init() fails the loop falls
// back to polling the BRAM.
//
// BRINGUP_PRINT 1 also prints every frame as text (decoded, raw words,
// reader stats, interrupt count). The decoder shows those lines too, but
// they're ~700 bytes a frame, so leave it off unless debugging.
#define BRINGUP_PRINT 0

// Frame trigger: axi_gpio_0 bit 0, ORed with the button into pattern_gen's
// i_enable (docs/pl-ps_interface_spec.md, "Frame Trigger"). FREE_RUN 1 holds
// it high once the interrupt is set up, so pattern_gen streams continuously
// (~46 frames/s at 100 MHz: 1920x1080 pixels + 99,000 blanking cycles) with
// no button press. FREE_RUN 0 leaves it low: one frame per button press.
// The HDMI build (scripts/bd/integrate.tcl, variant hdmi) has no axi_gpio_0:
// writing there would hit an unmapped address, so the trigger only exists
// when the platform has it.
#define FRAME_TRIGGER_ADDR      0xA0020000u     // axi_gpio_0 GPIO_DATA
#ifdef XPAR_XGPIO_0_BASEADDR
#define HAS_FRAME_TRIGGER 1
#else
#define HAS_FRAME_TRIGGER 0
#endif
#define FREE_RUN 1

// Per-stage PS time per frame (docs/evaluation_plan.md, item 3), from the A53
// generic timer. Every TIMING_WINDOW frames one text line goes out with
// min/mean/max in microseconds per stage; the decoder shows it as "| timing ...".
// Telemetry time includes waiting on the UART (outbyte polls the TX FIFO).
// TIMING_PRINT 0 still times, but prints nothing.
#define TIMING_PRINT  1
#define TIMING_WINDOW 300

enum { T_READ, T_CLASSIFY, T_TRACK, T_TELEMETRY, T_MEMORY, T_TOTAL, T_COUNT };
static const char *const stage_name[T_COUNT] = {
    "read", "classify", "track", "telemetry", "memory", "total"
};

typedef struct {
    uint64_t min, max, sum;
} StageTime;

static StageTime stage_time[T_COUNT];
static int timed_frames = 0;

static void timing_add(int stage, uint64_t start, uint64_t end)
{
    uint64_t dt = end - start;
    StageTime *s = &stage_time[stage];
    if (timed_frames == 0 || dt < s->min)
        s->min = dt;
    if (timed_frames == 0 || dt > s->max)
        s->max = dt;
    s->sum += dt;
}

// Print the window and start a new one
static void timing_report(void)
{
    xil_printf("timing %d frames, us min/mean/max:", timed_frames);
    for (int i = 0; i < T_COUNT; i++) {
        StageTime *s = &stage_time[i];
        xil_printf(" %s %d/%d/%d", stage_name[i], ps_timer_us(s->min),
                   ps_timer_us(s->sum / timed_frames), ps_timer_us(s->max));
        s->sum = 0;
    }
    xil_printf("\r\n");
    timed_frames = 0;
}

// Config --

static const ClassifierConfig config = {
    .unmatched_cost             = UNMATCHED_COST,
    .max_num_objects            = MAX_OBJECTS,
    .delta                      = DELTA,
    .use_translation_magnitude  = 1,
    .use_translation_angle      = 1,
    .use_rotation_center        = 1,
    .use_rotation_angle         = 0,    
};

// State --

// Ring buffer of classified frames (memory for classifier)
static ClassifiedFrame clf_memory[MEMORY_LEN];
static int clf_memory_count = 0;

// current classified frame and tracker state (track ids in tracker.current.tags)
static ClassifiedFrame clf_current;
static TrackerState tracker;
static int32_t spot_tags[MAX_CENTROIDS];     // track id per centroid, for telemetry

// Main --

int main(void)
{
    // First, before anything is printed: every byte after this is at TELEMETRY_BAUD
    int tel_ok = (telemetry_uart_init() == 0);

    // Stop the generator (after its current frame) before clearing the
    // headers, in case a previous run left the trigger high
#if HAS_FRAME_TRIGGER
    Xil_Out32(FRAME_TRIGGER_ADDR, 0);
#endif

    bram_init();
    bram_clear_headers();   // before the interrupt is enabled (see pl-ps spec, Reset)

    // Printed before interrupt_init(): if that hangs (e.g. the axi_intc isn't
    // reachable on the bus), this is the last line you see
    xil_printf("\r\ndebris_app: starting, initializing interrupts...\r\n");

    // Software-only centroiding benchmark, if run_board.tcl loaded frames
    // (evaluation item 4a). Runs before interrupts are on, so nothing
    // interrupts it.
    // A53 generic timer for the timing below: make sure it runs, and print
    // its rate so the numbers can be trusted (expect ~100 MHz)
    ps_timer_init();
    uint64_t c0 = ps_timer_now();
    xil_printf("debris_app: timer %d Hz, %s\r\n", (int)ps_timer_hz(),
               ps_timer_now() != c0 ? "counting" : "NOT COUNTING");

    sw_bench_run();

    // If interrupt setup fails, fall back to polling the BRAM headers
    int irq_ok = (interrupt_init() == 0);
    int use_irq = irq_ok;
    uint32_t irq_handled = 0;

    xil_printf("debris_app: BRAM at 0x%08x, interrupt init %s, %s\r\n", BRAM_BASE_ADDR,
               irq_ok ? "ok" : "FAILED", use_irq ? "waiting on interrupts" : "polling the BRAM");
    xil_printf("debris_app: telemetry %s\r\n", tel_ok ? "at 1500000 baud" : "UART init FAILED, still at boot baud");
    bram_print_headers();

    // HDMI build: bring up the RX (Si5342, video PHY, RX subsystem, EDID)
    if (hdmi_rx_present()) {
        if (!irq_ok || hdmi_rx_init((XScuGic *)interrupt_gic()) != 0)
            xil_printf("debris_app: HDMI RX init FAILED\r\n");
    }

#if !HAS_FRAME_TRIGGER
    xil_printf("debris_app: frames come from HDMI\r\n");
#elif FREE_RUN
    Xil_Out32(FRAME_TRIGGER_ADDR, 1);
    xil_printf("debris_app: free-running (frame trigger at 0x%08x held high)\r\n", FRAME_TRIGGER_ADDR);
#else
    xil_printf("debris_app: press BTN2 for a frame\r\n");
#endif

    while(1) {
        if (use_irq) {
            // wait for the next frame interrupt; the ISR only counts them
            uint32_t irq_now = frame_irq_count;
            if (irq_now == irq_handled)
                continue;
            irq_handled = irq_now;
        }

        // timestamps between stages: t[i] to t[i+1] is stage i
        uint64_t t[T_COUNT];

        // read newest frame from bram
        CentroidFrame new_frame;
        t[T_READ] = ps_timer_now();
        int frame_num = bram_read_frame(&new_frame);

        // no new frame available -- keep waiting. (A torn read means the PL
        // lapped us mid-copy; the newer frame's interrupt is already counted,
        // so the next pass picks it up.)
        if (frame_num < 0)
            continue;

#if BRINGUP_PRINT
        bram_print_frame(&new_frame, frame_irq_count);
        bram_print_raw_frame((uint32_t)frame_num);
        bram_print_stats();
#endif

        // classify the new frame
        t[T_CLASSIFY] = ps_timer_now();
        classifyFrame(clf_memory, clf_memory_count, &new_frame, &config, &clf_current);

        // track objects: matches + tags in tracker.current
        t[T_TRACK] = ps_timer_now();
        trackStep(&tracker, &clf_current, &config);
        trackTagsBySpot(&clf_current.labels, &tracker.current, spot_tags);

        // one packet per frame: centroids, labels and track ids
        t[T_TELEMETRY] = ps_timer_now();
        telemetry_send_frame(&clf_current.frame, &clf_current.labels, spot_tags,
                             bram_get_stats()->frames_skipped);

        // update classifier memory ring bufffer
        t[T_MEMORY] = ps_timer_now();
        if (clf_memory_count < MEMORY_LEN) {
            clf_memory[clf_memory_count++] = clf_current;
        } else {
            // shift memory left, add new frame at end
            for (int i = 0; i < MEMORY_LEN - 1; i++)
                clf_memory[i] = clf_memory[i + 1];
            clf_memory[MEMORY_LEN - 1] = clf_current;
        }

        uint64_t t_end;
        t_end = ps_timer_now();
        for (int i = T_READ; i < T_TOTAL; i++)
            timing_add(i, t[i], i + 1 < T_TOTAL ? t[i + 1] : t_end);
        timing_add(T_TOTAL, t[T_READ], t_end);
        if (++timed_frames == TIMING_WINDOW) {
#if TIMING_PRINT
            timing_report();
#else
            timed_frames = 0;
#endif
        }

        // TODO: write results back to PL for HDMI overlay
    }

    return 0;
}