/*
 * dynamic_periph.h — Companion AXI IP helpers on M_AXI_DP (0x80000000..0x83FFFFFF)
 *
 * Covers the reference Stage 3 peripherals and companion greg676:user:dynamic_sdio:1.0:
 *   - AMD axi_dma  (Simple Mode, default 0x80000000)
 *   - AMD axi_gpio (default 0x80010000)
 *   - dynamic_sdio (greg676:user:dynamic_sdio:1.0, default 0x80020000;
 *                   exact offsets from dynamic-sdio/ip_repo/dynamic_sdio_1.0/doc/csr.csv)
 */

#ifndef DYNAMIC_PERIPH_H
#define DYNAMIC_PERIPH_H

#include "dynamic_mcu.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Default M_AXI_DP base addresses in Pt V2 Stage 3 mcu_bd */
#ifndef DMCU_AXI_DMA_BASE
#define DMCU_AXI_DMA_BASE   0x80000000UL
#endif

#ifndef DMCU_AXI_GPIO_BASE
#define DMCU_AXI_GPIO_BASE  0x80010000UL
#endif

#ifndef DMCU_SDIO_BASE
#define DMCU_SDIO_BASE      0x80020000UL
#endif

/* -------------------------------------------------------------------------- */
/* AMD axi_gpio                                                               */
/* -------------------------------------------------------------------------- */

#define AXI_GPIO_DATA_OFF   0x00UL
#define AXI_GPIO_TRI_OFF    0x04UL
#define AXI_GPIO2_DATA_OFF  0x08UL
#define AXI_GPIO2_TRI_OFF   0x0CUL

static inline void axi_gpio_set_dir(uint32_t base, uint32_t tri_mask) {
    dmcu_reg_write(base + AXI_GPIO_TRI_OFF, tri_mask);
}

static inline void axi_gpio_write(uint32_t base, uint32_t val) {
    dmcu_reg_write(base + AXI_GPIO_DATA_OFF, val);
}

static inline uint32_t axi_gpio_read(uint32_t base) {
    return dmcu_reg_read(base + AXI_GPIO_DATA_OFF);
}

/* -------------------------------------------------------------------------- */
/* AMD axi_dma (Simple Mode, S_AXI_DDR @ 0x40000000)                          */
/* -------------------------------------------------------------------------- */

#define AXI_DMA_MM2S_DMACR   0x00UL
#define AXI_DMA_MM2S_DMASR   0x04UL
#define AXI_DMA_MM2S_SA      0x18UL
#define AXI_DMA_MM2S_LENGTH  0x28UL

#define AXI_DMA_S2MM_DMACR   0x30UL
#define AXI_DMA_S2MM_DMASR   0x34UL
#define AXI_DMA_S2MM_DA      0x48UL
#define AXI_DMA_S2MM_LENGTH  0x58UL

#define AXI_DMA_CR_RS        (1UL << 0)   /* Run/Stop */
#define AXI_DMA_CR_RESET     (1UL << 2)   /* Soft reset */
#define AXI_DMA_CR_IOC_IRQ   (1UL << 12)  /* Interrupt on complete enable */

#define AXI_DMA_SR_HALTED    (1UL << 0)
#define AXI_DMA_SR_IDLE      (1UL << 1)
#define AXI_DMA_SR_IOC_IRQ   (1UL << 12)
#define AXI_DMA_SR_ERR_MASK  (0x7UL << 4) /* DMAIntErr | DMASlvErr | DMADecErr */

static inline void axi_dma_reset(uint32_t base) {
    dmcu_reg_write(base + AXI_DMA_MM2S_DMACR, AXI_DMA_CR_RESET);
    dmcu_reg_write(base + AXI_DMA_S2MM_DMACR, AXI_DMA_CR_RESET);
    while ((dmcu_reg_read(base + AXI_DMA_MM2S_DMACR) & AXI_DMA_CR_RESET) != 0U ||
           (dmcu_reg_read(base + AXI_DMA_S2MM_DMACR) & AXI_DMA_CR_RESET) != 0U) {
    }
}

/* Start a Simple Mode loopback transfer (S2MM armed first, then MM2S). */
static inline void axi_dma_loopback_start(uint32_t base, uint32_t src_addr,
                                          uint32_t dst_addr, uint32_t len_bytes,
                                          int enable_irq) {
    uint32_t cr = AXI_DMA_CR_RS | (enable_irq ? AXI_DMA_CR_IOC_IRQ : 0U);
    dmcu_reg_write(base + AXI_DMA_S2MM_DMACR, cr);
    dmcu_reg_write(base + AXI_DMA_S2MM_DA, dst_addr);
    dmcu_reg_write(base + AXI_DMA_S2MM_LENGTH, len_bytes);

    dmcu_reg_write(base + AXI_DMA_MM2S_DMACR, cr);
    dmcu_reg_write(base + AXI_DMA_MM2S_SA, src_addr);
    dmcu_reg_write(base + AXI_DMA_MM2S_LENGTH, len_bytes);
}

/* Returns 0 on clean completion, or non-zero error mask. */
static inline uint32_t axi_dma_loopback_wait(uint32_t base) {
    uint32_t m_sr, s_sr;
    do {
        m_sr = dmcu_reg_read(base + AXI_DMA_MM2S_DMASR);
        s_sr = dmcu_reg_read(base + AXI_DMA_S2MM_DMASR);
    } while (((m_sr & AXI_DMA_SR_IDLE) == 0U || (s_sr & AXI_DMA_SR_IDLE) == 0U) &&
             ((m_sr | s_sr) & AXI_DMA_SR_ERR_MASK) == 0U);
    /* Clear IOC interrupt status bits (W1C) */
    dmcu_reg_write(base + AXI_DMA_MM2S_DMASR, AXI_DMA_SR_IOC_IRQ);
    dmcu_reg_write(base + AXI_DMA_S2MM_DMASR, AXI_DMA_SR_IOC_IRQ);
    return (m_sr | s_sr) & AXI_DMA_SR_ERR_MASK;
}

/* -------------------------------------------------------------------------- */
/* Companion greg676:user:dynamic_sdio:1.0 (LiteX litesdcard)                 */
/* Exact offsets from dynamic-sdio/ip_repo/dynamic_sdio_1.0/doc/csr.csv       */
/* -------------------------------------------------------------------------- */

#define SDIO_IDENTIFIER_MEM             0x0000UL
#define SDIO_PHY_CARD_DETECT            0x0800UL
#define SDIO_PHY_CLOCKER_DIVIDER        0x0804UL
#define SDIO_PHY_INIT_INITIALIZE        0x0808UL
#define SDIO_PHY_CMDR_TIMEOUT           0x080CUL
#define SDIO_PHY_DATAW_STATUS           0x0810UL
#define SDIO_PHY_DATAR_TIMEOUT          0x0814UL
#define SDIO_PHY_SETTINGS               0x0818UL
#define SDIO_CORE_CMD_ARGUMENT          0x081CUL
#define SDIO_CORE_CMD_COMMAND           0x0820UL
#define SDIO_CORE_CMD_SEND              0x0824UL
#define SDIO_CORE_CMD_RESPONSE0         0x0828UL  /* 4 x 32-bit words (big-endian CSR) */
#define SDIO_CORE_CMD_EVENT             0x0838UL
#define SDIO_CORE_DATA_EVENT            0x083CUL
#define SDIO_CORE_BLOCK_LENGTH          0x0840UL
#define SDIO_CORE_BLOCK_COUNT           0x0844UL
#define SDIO_BLOCK2MEM_DMA_BASE_HI      0x0848UL  /* 64-bit CSR, big-endian word order */
#define SDIO_BLOCK2MEM_DMA_BASE_LO      0x084CUL
#define SDIO_BLOCK2MEM_DMA_LENGTH       0x0850UL
#define SDIO_BLOCK2MEM_DMA_ENABLE       0x0854UL
#define SDIO_BLOCK2MEM_DMA_DONE         0x0858UL
#define SDIO_BLOCK2MEM_DMA_LOOP         0x085CUL
#define SDIO_BLOCK2MEM_DMA_OFFSET       0x0860UL
#define SDIO_MEM2BLOCK_DMA_BASE_HI      0x0864UL  /* 64-bit CSR, big-endian word order */
#define SDIO_MEM2BLOCK_DMA_BASE_LO      0x0868UL
#define SDIO_MEM2BLOCK_DMA_LENGTH       0x086CUL
#define SDIO_MEM2BLOCK_DMA_ENABLE       0x0870UL
#define SDIO_MEM2BLOCK_DMA_DONE         0x0874UL
#define SDIO_MEM2BLOCK_DMA_LOOP         0x0878UL
#define SDIO_MEM2BLOCK_DMA_OFFSET       0x087CUL
#define SDIO_EV_STATUS                  0x0880UL
#define SDIO_EV_PENDING                 0x0884UL
#define SDIO_EV_ENABLE                  0x0888UL

/* LiteX CSR ordering is big-endian: high 32-bit word at +0, low 32-bit word at +4. */
static inline void sdio_block2mem_dma_start(uint32_t base, uint32_t ddr_addr, uint32_t len_bytes) {
    dmcu_reg_write(base + SDIO_BLOCK2MEM_DMA_ENABLE, 0U);
    dmcu_reg_write(base + SDIO_BLOCK2MEM_DMA_BASE_HI, 0U);
    dmcu_reg_write(base + SDIO_BLOCK2MEM_DMA_BASE_LO, ddr_addr);
    dmcu_reg_write(base + SDIO_BLOCK2MEM_DMA_LENGTH, len_bytes);
    dmcu_reg_write(base + SDIO_BLOCK2MEM_DMA_LOOP, 0U);
    dmcu_reg_write(base + SDIO_BLOCK2MEM_DMA_ENABLE, 1U);
}

static inline void sdio_mem2block_dma_start(uint32_t base, uint32_t ddr_addr, uint32_t len_bytes) {
    dmcu_reg_write(base + SDIO_MEM2BLOCK_DMA_ENABLE, 0U);
    dmcu_reg_write(base + SDIO_MEM2BLOCK_DMA_BASE_HI, 0U);
    dmcu_reg_write(base + SDIO_MEM2BLOCK_DMA_BASE_LO, ddr_addr);
    dmcu_reg_write(base + SDIO_MEM2BLOCK_DMA_LENGTH, len_bytes);
    dmcu_reg_write(base + SDIO_MEM2BLOCK_DMA_LOOP, 0U);
    dmcu_reg_write(base + SDIO_MEM2BLOCK_DMA_ENABLE, 1U);
}

static inline void sdio_identifier_read(uint32_t base, char *buf, size_t max_len) {
    if (max_len == 0) {
        return;
    }
    size_t i = 0;
    for (; i + 1 < max_len; i++) {
        uint32_t ch = dmcu_reg_read(base + SDIO_IDENTIFIER_MEM + (uint32_t)(i * 4U)) & 0xFFU;
        if (ch == 0U) {
            break;
        }
        buf[i] = (char)ch;
    }
    buf[i] = '\0';
}

#ifdef __cplusplus
}
#endif

#endif /* DYNAMIC_PERIPH_H */
