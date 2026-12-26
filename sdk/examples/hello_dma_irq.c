/*
 * hello_dma_irq.c — Reference bare-metal application for dynamic_mcu
 *
 * Demonstrates:
 *   1. Mirrored UART banner + SoC identifier readout (/dev/ttyUSB1 & /dev/ttyACM0)
 *   2. Distinct ~4 Hz onboard LED blink on leds[7:4] (standing Pt V2 LED rule)
 *   3. 1 MiB LiteDRAMCopyDMA transfer with cache flush, verification, and MiB/s readout
 *   4. ext_irq[7:0] (VexRiscv IRQ 2) enable, status polling, and C trap handler
 */

#include "dynamic_mcu.h"
#include "dynamic_periph.h"

#define DMA_SRC_ADDR   0x41000000UL
#define DMA_DST_ADDR   0x42000000UL
#define DMA_LEN_BYTES  (1024UL * 1024UL)  /* 1 MiB (multiple of 16 bytes) */

static volatile uint32_t g_ext_irq_count = 0U;
static volatile uint8_t  g_last_ext_irq_mask = 0U;

void dynamic_mcu_trap_handler(uint32_t mcause) {
    /* Bit 31 set => asynchronous interrupt */
    if ((mcause & 0x80000000UL) != 0U) {
        uint32_t pending = dmcu_irq_pending();
        if ((pending & (1UL << DMCU_IRQ_EXT)) != 0U) {
            uint8_t ext_p = dmcu_ext_irq_pending();
            g_last_ext_irq_mask = ext_p;
            g_ext_irq_count++;
            /* Clear latched pending bits (level-high sources must also be cleared at the peripheral) */
            dmcu_ext_irq_clear(ext_p);
        }
    }
}

int main(void) {
    char ident[64];
    dmcu_identifier_read(ident, sizeof(ident));

    dmcu_uart_puts("\n=== dynamic-mcu Bare-Metal SDK Example ===\n");
    dmcu_uart_puts("SoC ID : ");
    dmcu_uart_puts(ident);
    dmcu_uart_puts("\n");

    /* 1. Prepare 1 MiB source/destination buffers in DDR3 */
    volatile uint32_t *src = (volatile uint32_t *)(uintptr_t)DMA_SRC_ADDR;
    volatile uint32_t *dst = (volatile uint32_t *)(uintptr_t)DMA_DST_ADDR;
    const uint32_t words = DMA_LEN_BYTES / 4U;

    for (uint32_t i = 0; i < words; i++) {
        src[i] = 0x5A000000UL ^ i;
        dst[i] = 0xA5A5A5A5UL;
    }

    /* Flush CPU D-cache and 8 KiB L2 before DMA reads DDR3 */
    dmcu_cache_flush_all();

    /* 2. Run 1 MiB internal LiteDRAMCopyDMA */
    dmcu_dma_copy_start(DMA_SRC_ADDR, DMA_DST_ADDR, DMA_LEN_BYTES);
    uint32_t cycles = dmcu_dma_copy_wait();

    /* Invalidate/flush caches before CPU inspects DMA destination */
    dmcu_cache_flush_all();

    uint32_t mismatches = 0U;
    for (uint32_t i = 0; i < words; i++) {
        if (dst[i] != (0x5A000000UL ^ i)) {
            mismatches++;
        }
    }

    uint32_t mibs_x100 = dmcu_dma_copy_mibs_x100(DMA_LEN_BYTES, cycles);
    dmcu_uart_puts("CopyDMA 1 MiB cycles : ");
    dmcu_uart_putu32(cycles);
    dmcu_uart_puts(" (");
    dmcu_uart_putu32(mibs_x100 / 100U);
    dmcu_uart_putc('.');
    uint32_t frac = mibs_x100 % 100U;
    if (frac < 10U) {
        dmcu_uart_putc('0');
    }
    dmcu_uart_putu32(frac);
    dmcu_uart_puts(" MiB/s), mismatches = ");
    dmcu_uart_putu32(mismatches);
    dmcu_uart_puts("\n");

    /* 3. Enable ext_irq[7:0] on VexRiscv IRQ 2 (e.g. axi_dma_0 on bits [1:0]) */
    dmcu_ext_irq_clear(0xFFU);
    dmcu_ext_irq_enable(0x03U);
    dmcu_irq_setmask(1UL << DMCU_IRQ_EXT);
    dmcu_irq_global_enable();

    dmcu_uart_puts("ext_irq status = ");
    dmcu_uart_puthex32(dmcu_ext_irq_status());
    dmcu_uart_puts(", count = ");
    dmcu_uart_putu32(g_ext_irq_count);
    dmcu_uart_puts("\n");

    /* 4. Blink leds[7:4] at ~4 Hz (125 ms half-period) — distinct from the leds[0] LED ID (1 quick blink + 0.5 s off) */
    dmcu_uart_puts("Blinking leds[7:4] at 4 Hz...\n");
    uint8_t phase = 0U;
    for (;;) {
        dmcu_leds_set(phase ? 0x0AU : 0x05U);
        phase ^= 1U;
        dmcu_delay_ms(125U);
    }

    return 0;
}
