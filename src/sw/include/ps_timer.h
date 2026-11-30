#ifndef PS_TIMER_H
#define PS_TIMER_H

// A53 generic timer, read straight from the system registers (what the BSP's
// XTime_GetTime reads). The Vitis 2025.2 SDT BSP has no xtime_l.h, so this
// avoids depending on where the BSP keeps its timer API.
//   CNTPCT_EL0: the system counter, counting since the counter was enabled
//   CNTFRQ_EL0: its frequency in Hz, set by the BSP's boot code
// ps_timer_init() enables the system counter (IOU_SCNTRS) if nothing has yet;
// psu_init normally does. Board only (AArch64).

#include <stdint.h>
#include "xil_io.h"

#define IOU_SCNTRS_CNTCR    0xFF260000u     // counter control, bit 0 = enable
#define IOU_SCNTRS_FREQ     0xFF260020u     // base frequency ID

static inline uint64_t ps_timer_now(void)
{
    uint64_t v;
    __asm__ volatile("isb\n\tmrs %0, cntpct_el0" : "=r"(v) : : "memory");
    return v;
}

static inline uint64_t ps_timer_hz(void)
{
    uint64_t v;
    __asm__ volatile("mrs %0, cntfrq_el0" : "=r"(v));
    return v;
}

static inline void ps_timer_init(void)
{
    if (!(Xil_In32(IOU_SCNTRS_CNTCR) & 1u)) {
        Xil_Out32(IOU_SCNTRS_FREQ, (uint32_t)ps_timer_hz());
        Xil_Out32(IOU_SCNTRS_CNTCR, 1u);
    }
}

static inline int ps_timer_us(uint64_t ticks)
{
    uint64_t hz = ps_timer_hz();
    return hz ? (int)(ticks * 1000000u / hz) : -1;
}

#endif
