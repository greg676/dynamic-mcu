/*
 * dynamic_mcu.h — Bare-metal C SDK for greg676:user:dynamic_mcu:1.0
 *
 * Ground-truth CSR and memory map matching ip_repo/dynamic_mcu_1.0/csr.csv
 * (LiteX VexRiscv_Debug RV32IM @ 100 MHz, 256 MiB DDR3, 8 KiB L2 cache).
 */

#ifndef DYNAMIC_MCU_H
#define DYNAMIC_MCU_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* -------------------------------------------------------------------------- */
/* System constants & memory map                                              */
/* -------------------------------------------------------------------------- */

#define DMCU_SYS_CLK_HZ        100000000UL
#define DMCU_L2_SIZE           8192UL
#define DMCU_DRAM_WORD_BYTES   16UL

#define DMCU_ROM_BASE          0x00000000UL
#define DMCU_ROM_SIZE          0x00010000UL  /* 64 KiB */
#define DMCU_SRAM_BASE         0x10000000UL
#define DMCU_SRAM_SIZE         0x00008000UL  /* 32 KiB */
#define DMCU_DDR3_BASE         0x40000000UL
#define DMCU_DDR3_SIZE         0x10000000UL  /* 256 MiB */
#define DMCU_M_AXI_DP_BASE     0x80000000UL
#define DMCU_M_AXI_DP_SIZE     0x04000000UL  /* 64 MiB */
#define DMCU_CSR_BASE          0xF0000000UL
#define DMCU_CSR_SIZE          0x00010000UL  /* 64 KiB */
#define DMCU_DEBUG_BASE        0xF00F0000UL

/* VexRiscv interrupt numbers (csr.csv) */
#define DMCU_IRQ_TIMER0        0U
#define DMCU_IRQ_UART          1U
#define DMCU_IRQ_EXT           2U

/* VexRiscv custom & standard CSR encodings */
#define DMCU_CSR_IRQ_MASK      0xBC0
#define DMCU_CSR_IRQ_PENDING   0xFC0
#define DMCU_MSTATUS_MIE       (1UL << 3)
#define DMCU_MIE_MEIE          (1UL << 11)

/* -------------------------------------------------------------------------- */
/* Exact CSR register addresses (from ip_repo/dynamic_mcu_1.0/csr.csv)        */
/* -------------------------------------------------------------------------- */

/* AXI4-Stream <-> DDR3 DMA (axis_dma @ 0xF0000000) */
#define DMCU_AXIS_DMA_WRITER_BASE    0xF0000000UL
#define DMCU_AXIS_DMA_WRITER_LENGTH  0xF0000004UL
#define DMCU_AXIS_DMA_WRITER_ENABLE  0xF0000008UL
#define DMCU_AXIS_DMA_WRITER_DONE    0xF000000CUL
#define DMCU_AXIS_DMA_WRITER_LOOP    0xF0000010UL
#define DMCU_AXIS_DMA_WRITER_OFFSET  0xF0000014UL
#define DMCU_AXIS_DMA_READER_BASE    0xF0000018UL
#define DMCU_AXIS_DMA_READER_LENGTH  0xF000001CUL
#define DMCU_AXIS_DMA_READER_ENABLE  0xF0000020UL
#define DMCU_AXIS_DMA_READER_DONE    0xF0000024UL
#define DMCU_AXIS_DMA_READER_LOOP    0xF0000028UL
#define DMCU_AXIS_DMA_READER_OFFSET  0xF000002CUL

/* SoC control (ctrl @ 0xF0000800) */
#define DMCU_CTRL_RESET              0xF0000800UL
#define DMCU_CTRL_SCRATCH            0xF0000804UL
#define DMCU_CTRL_BUS_ERRORS         0xF0000808UL

/* Internal LiteDRAMCopyDMA + cycle counter (dma @ 0xF0001800) */
#define DMCU_DMA_READER_BASE         0xF0001800UL
#define DMCU_DMA_READER_LENGTH       0xF0001804UL
#define DMCU_DMA_READER_ENABLE       0xF0001808UL
#define DMCU_DMA_READER_DONE         0xF000180CUL
#define DMCU_DMA_READER_LOOP         0xF0001810UL
#define DMCU_DMA_READER_OFFSET       0xF0001814UL
#define DMCU_DMA_WRITER_BASE         0xF0001818UL
#define DMCU_DMA_WRITER_LENGTH       0xF000181CUL
#define DMCU_DMA_WRITER_ENABLE       0xF0001820UL
#define DMCU_DMA_WRITER_DONE         0xF0001824UL
#define DMCU_DMA_WRITER_LOOP         0xF0001828UL
#define DMCU_DMA_WRITER_OFFSET       0xF000182CUL
#define DMCU_DMA_CYCLES              0xF0001830UL

/* External active-high level interrupts ext_irq[7:0] (ext_irq @ 0xF0002000) */
#define DMCU_EXT_IRQ_EV_STATUS       0xF0002000UL
#define DMCU_EXT_IRQ_EV_PENDING      0xF0002004UL
#define DMCU_EXT_IRQ_EV_ENABLE       0xF0002008UL

/* SoC identifier string ROM (identifier_mem @ 0xF0002800) */
#define DMCU_IDENTIFIER_MEM          0xF0002800UL

/* Status LEDs: bits [3:0] drive leds[7:4] (leds @ 0xF0003000) */
#define DMCU_LEDS_OUT                0xF0003000UL

/* 32-bit down-counting timer (timer0 @ 0xF0004000) */
#define DMCU_TIMER0_LOAD             0xF0004000UL
#define DMCU_TIMER0_RELOAD           0xF0004004UL
#define DMCU_TIMER0_EN               0xF0004008UL
#define DMCU_TIMER0_UPDATE_VALUE     0xF000400CUL
#define DMCU_TIMER0_VALUE            0xF0004010UL
#define DMCU_TIMER0_EV_STATUS        0xF0004014UL
#define DMCU_TIMER0_EV_PENDING       0xF0004018UL
#define DMCU_TIMER0_EV_ENABLE        0xF000401CUL

/* UART (mirrored to FTDI /dev/ttyUSB1 and CMSIS-DAP /dev/ttyACM0 @ 0xF0004800) */
#define DMCU_UART_RXTX               0xF0004800UL
#define DMCU_UART_TXFULL             0xF0004804UL
#define DMCU_UART_RXEMPTY            0xF0004808UL
#define DMCU_UART_EV_STATUS          0xF000480CUL
#define DMCU_UART_EV_PENDING         0xF0004810UL
#define DMCU_UART_EV_ENABLE          0xF0004814UL
#define DMCU_UART_TXEMPTY            0xF0004818UL
#define DMCU_UART_RXFULL             0xF000481CUL

#define DMCU_UART_EV_TX              (1U << 0)
#define DMCU_UART_EV_RX              (1U << 1)

/* -------------------------------------------------------------------------- */
/* MMIO helpers                                                               */
/* -------------------------------------------------------------------------- */

static inline uint32_t dmcu_reg_read(uint32_t addr) {
    return *(volatile uint32_t *)(uintptr_t)addr;
}

static inline void dmcu_reg_write(uint32_t addr, uint32_t val) {
    *(volatile uint32_t *)(uintptr_t)addr = val;
}

/* -------------------------------------------------------------------------- */
/* Cache maintenance (VexRiscv L1 I/D + 8 KiB LiteDRAM L2)                    */
/* -------------------------------------------------------------------------- */

static inline void dmcu_icache_flush(void) {
    __asm__ volatile (
        ".word 0x100F\n"
        "nop\nnop\nnop\nnop\nnop\n"
        ::: "memory"
    );
}

static inline void dmcu_dcache_flush(void) {
    __asm__ volatile (".word 0x500F\n" ::: "memory");
}

/* Evict the 8 KiB write-back L2 cache by reading 2 * L2_SIZE bytes of DDR3. */
static inline void dmcu_l2_flush(void) {
    volatile uint32_t *ram = (volatile uint32_t *)(uintptr_t)DMCU_DDR3_BASE;
    for (uint32_t i = 0; i < (2U * DMCU_L2_SIZE) / 4U; i++) {
        (void)ram[i];
    }
}

/* Call before/after DMA transfers touching CPU-cached DDR3 buffers. */
static inline void dmcu_cache_flush_all(void) {
    dmcu_dcache_flush();
    dmcu_l2_flush();
    dmcu_dcache_flush();
}

/* -------------------------------------------------------------------------- */
/* Identifier string                                                          */
/* -------------------------------------------------------------------------- */

static inline void dmcu_identifier_read(char *buf, size_t max_len) {
    if (max_len == 0) {
        return;
    }
    size_t i = 0;
    for (; i + 1 < max_len; i++) {
        uint32_t ch = dmcu_reg_read(DMCU_IDENTIFIER_MEM + (uint32_t)(i * 4U)) & 0xFFU;
        if (ch == 0U) {
            break;
        }
        buf[i] = (char)ch;
    }
    buf[i] = '\0';
}

/* -------------------------------------------------------------------------- */
/* Status LEDs (leds[7:4]; leds[0]=LED ID 1 blink + 0.5s off, [1]=PLL, [2]=DMA done)            */
/* -------------------------------------------------------------------------- */

static inline void dmcu_leds_set(uint8_t value) {
    dmcu_reg_write(DMCU_LEDS_OUT, (uint32_t)(value & 0x0FU));
}

static inline uint8_t dmcu_leds_get(void) {
    return (uint8_t)(dmcu_reg_read(DMCU_LEDS_OUT) & 0x0FU);
}

/* -------------------------------------------------------------------------- */
/* Timer0 polling delays                                                      */
/* -------------------------------------------------------------------------- */

static inline void dmcu_delay_cycles(uint32_t cycles) {
    if (cycles == 0U) {
        return;
    }
    dmcu_reg_write(DMCU_TIMER0_EN, 0U);
    dmcu_reg_write(DMCU_TIMER0_RELOAD, 0U);
    dmcu_reg_write(DMCU_TIMER0_LOAD, cycles);
    dmcu_reg_write(DMCU_TIMER0_EN, 1U);
    for (;;) {
        dmcu_reg_write(DMCU_TIMER0_UPDATE_VALUE, 1U);
        if (dmcu_reg_read(DMCU_TIMER0_VALUE) == 0U) {
            break;
        }
    }
    dmcu_reg_write(DMCU_TIMER0_EN, 0U);
}

static inline void dmcu_delay_us(uint32_t us) {
    dmcu_delay_cycles(us * (uint32_t)(DMCU_SYS_CLK_HZ / 1000000UL));
}

static inline void dmcu_delay_ms(uint32_t ms) {
    while (ms--) {
        dmcu_delay_cycles((uint32_t)(DMCU_SYS_CLK_HZ / 1000UL));
    }
}

/* -------------------------------------------------------------------------- */
/* UART (polled, works simultaneously on FTDI and CMSIS-DAP probe UART)       */
/* -------------------------------------------------------------------------- */

static inline void dmcu_uart_putc(char c) {
    while (dmcu_reg_read(DMCU_UART_TXFULL) != 0U) {
    }
    dmcu_reg_write(DMCU_UART_RXTX, (uint32_t)(uint8_t)c);
}

static inline void dmcu_uart_puts(const char *s) {
    while (*s != '\0') {
        if (*s == '\n') {
            dmcu_uart_putc('\r');
        }
        dmcu_uart_putc(*s++);
    }
}

static inline void dmcu_uart_puthex32(uint32_t v) {
    static const char hex[] = "0123456789abcdef";
    dmcu_uart_puts("0x");
    for (int shift = 28; shift >= 0; shift -= 4) {
        dmcu_uart_putc(hex[(v >> shift) & 0xFU]);
    }
}

static inline void dmcu_uart_putu32(uint32_t v) {
    char buf[11];
    int i = 0;
    if (v == 0U) {
        dmcu_uart_putc('0');
        return;
    }
    while (v > 0U) {
        buf[i++] = (char)('0' + (v % 10U));
        v /= 10U;
    }
    while (i-- > 0) {
        dmcu_uart_putc(buf[i]);
    }
}

/* Returns 0..255 on received byte, or -1 if RX FIFO is empty. */
static inline int dmcu_uart_getc_nonblock(void) {
    if (dmcu_reg_read(DMCU_UART_RXEMPTY) != 0U) {
        return -1;
    }
    uint32_t ch = dmcu_reg_read(DMCU_UART_RXTX) & 0xFFU;
    dmcu_reg_write(DMCU_UART_EV_PENDING, DMCU_UART_EV_RX);
    return (int)ch;
}

static inline void dmcu_uart_tx_flush(void) {
    while (dmcu_reg_read(DMCU_UART_TXEMPTY) == 0U) {
    }
}

/* -------------------------------------------------------------------------- */
/* Internal LiteDRAMCopyDMA (DDR3-to-DDR3 copy + hardware dma_cycles)         */
/*                                                                            */
/* Note: CSR base registers take DDR3 byte offsets (0x40000000 -> offset 0).  */
/* Lengths must be multiples of 16 bytes (DMCU_DRAM_WORD_BYTES).              */
/* -------------------------------------------------------------------------- */

static inline uint32_t dmcu_ddr_offset(uint32_t addr_or_offset) {
    return (addr_or_offset >= DMCU_DDR3_BASE)
               ? (addr_or_offset - (uint32_t)DMCU_DDR3_BASE)
               : addr_or_offset;
}

static inline void dmcu_dma_copy_stop(void) {
    dmcu_reg_write(DMCU_DMA_READER_ENABLE, 0U);
    dmcu_reg_write(DMCU_DMA_WRITER_ENABLE, 0U);
}

static inline void dmcu_dma_copy_start(uint32_t src_addr, uint32_t dst_addr, uint32_t len_bytes) {
    dmcu_dma_copy_stop();
    dmcu_reg_write(DMCU_DMA_READER_BASE, dmcu_ddr_offset(src_addr));
    dmcu_reg_write(DMCU_DMA_READER_LENGTH, len_bytes);
    dmcu_reg_write(DMCU_DMA_READER_LOOP, 0U);
    dmcu_reg_write(DMCU_DMA_WRITER_BASE, dmcu_ddr_offset(dst_addr));
    dmcu_reg_write(DMCU_DMA_WRITER_LENGTH, len_bytes);
    dmcu_reg_write(DMCU_DMA_WRITER_LOOP, 0U);
    /* Enable writer first so the FIFO drains immediately when reader starts. */
    dmcu_reg_write(DMCU_DMA_WRITER_ENABLE, 1U);
    dmcu_reg_write(DMCU_DMA_READER_ENABLE, 1U);
}

static inline int dmcu_dma_copy_done(void) {
    return (dmcu_reg_read(DMCU_DMA_WRITER_DONE) & 1U) != 0U;
}

static inline uint32_t dmcu_dma_copy_cycles(void) {
    return dmcu_reg_read(DMCU_DMA_CYCLES);
}

/* Wait for completion, capture dma_cycles, and disable reader/writer. */
static inline uint32_t dmcu_dma_copy_wait(void) {
    while (!dmcu_dma_copy_done()) {
    }
    uint32_t cycles = dmcu_dma_copy_cycles();
    dmcu_dma_copy_stop();
    return cycles;
}

/* Compute copy throughput in MiB/s * 100 (fixed-point, avoids libgcc float). */
static inline uint32_t dmcu_dma_copy_mibs_x100(uint32_t len_bytes, uint32_t cycles) {
    if (cycles == 0U) {
        return 0U;
    }
    uint64_t num = (uint64_t)len_bytes * 10000000000ULL;
    uint64_t den = (uint64_t)cycles * 1048576ULL;
    return (uint32_t)(num / den);
}

/* -------------------------------------------------------------------------- */
/* AXI4-Stream <-> DDR3 DMA (S_AXIS writer -> DDR3, DDR3 -> M_AXIS reader)    */
/* -------------------------------------------------------------------------- */

static inline void dmcu_axis_writer_stop(void) {
    dmcu_reg_write(DMCU_AXIS_DMA_WRITER_ENABLE, 0U);
}

static inline void dmcu_axis_writer_start(uint32_t dst_addr, uint32_t len_bytes, uint32_t loop) {
    dmcu_axis_writer_stop();
    dmcu_reg_write(DMCU_AXIS_DMA_WRITER_BASE, dmcu_ddr_offset(dst_addr));
    dmcu_reg_write(DMCU_AXIS_DMA_WRITER_LENGTH, len_bytes);
    dmcu_reg_write(DMCU_AXIS_DMA_WRITER_LOOP, loop ? 1U : 0U);
    dmcu_reg_write(DMCU_AXIS_DMA_WRITER_ENABLE, 1U);
}

static inline int dmcu_axis_writer_done(void) {
    return (dmcu_reg_read(DMCU_AXIS_DMA_WRITER_DONE) & 1U) != 0U;
}

static inline uint32_t dmcu_axis_writer_offset(void) {
    return dmcu_reg_read(DMCU_AXIS_DMA_WRITER_OFFSET);
}

static inline void dmcu_axis_reader_stop(void) {
    dmcu_reg_write(DMCU_AXIS_DMA_READER_ENABLE, 0U);
}

static inline void dmcu_axis_reader_start(uint32_t src_addr, uint32_t len_bytes, uint32_t loop) {
    dmcu_axis_reader_stop();
    dmcu_reg_write(DMCU_AXIS_DMA_READER_BASE, dmcu_ddr_offset(src_addr));
    dmcu_reg_write(DMCU_AXIS_DMA_READER_LENGTH, len_bytes);
    dmcu_reg_write(DMCU_AXIS_DMA_READER_LOOP, loop ? 1U : 0U);
    dmcu_reg_write(DMCU_AXIS_DMA_READER_ENABLE, 1U);
}

static inline int dmcu_axis_reader_done(void) {
    return (dmcu_reg_read(DMCU_AXIS_DMA_READER_DONE) & 1U) != 0U;
}

static inline uint32_t dmcu_axis_reader_offset(void) {
    return dmcu_reg_read(DMCU_AXIS_DMA_READER_OFFSET);
}

/* -------------------------------------------------------------------------- */
/* VexRiscv interrupts & ext_irq[7:0] (VexRiscv IRQ 2, active-high level)     */
/* -------------------------------------------------------------------------- */

static inline void dmcu_irq_global_enable(void) {
    __asm__ volatile ("csrs mie, %0" :: "r"(DMCU_MIE_MEIE));
    __asm__ volatile ("csrs mstatus, %0" :: "i"(DMCU_MSTATUS_MIE));
}

static inline void dmcu_irq_global_disable(void) {
    __asm__ volatile ("csrc mstatus, %0" :: "i"(DMCU_MSTATUS_MIE));
}

static inline void dmcu_irq_setmask(uint32_t mask) {
    __asm__ volatile ("csrw %0, %1" :: "i"(DMCU_CSR_IRQ_MASK), "r"(mask));
}

static inline uint32_t dmcu_irq_getmask(void) {
    uint32_t mask;
    __asm__ volatile ("csrr %0, %1" : "=r"(mask) : "i"(DMCU_CSR_IRQ_MASK));
    return mask;
}

static inline uint32_t dmcu_irq_pending(void) {
    uint32_t pending;
    __asm__ volatile ("csrr %0, %1" : "=r"(pending) : "i"(DMCU_CSR_IRQ_PENDING));
    return pending;
}

static inline uint8_t dmcu_ext_irq_status(void) {
    return (uint8_t)(dmcu_reg_read(DMCU_EXT_IRQ_EV_STATUS) & 0xFFU);
}

static inline uint8_t dmcu_ext_irq_pending(void) {
    return (uint8_t)(dmcu_reg_read(DMCU_EXT_IRQ_EV_PENDING) & 0xFFU);
}

static inline void dmcu_ext_irq_clear(uint8_t mask) {
    dmcu_reg_write(DMCU_EXT_IRQ_EV_PENDING, (uint32_t)mask);
}

static inline void dmcu_ext_irq_enable(uint8_t mask) {
    dmcu_reg_write(DMCU_EXT_IRQ_EV_ENABLE, (uint32_t)mask);
}

/* Override this weak C trap/IRQ handler in your application if using IRQs. */
void dynamic_mcu_trap_handler(uint32_t mcause);

#ifdef __cplusplus
}
#endif

#endif /* DYNAMIC_MCU_H */
