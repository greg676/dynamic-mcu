# dynamic-mcu — Architecture & Bare-Metal C SDK

**Repository:** [greg676/dynamic-mcu](https://github.com/greg676/dynamic-mcu)  
**Packaged Vivado IP:** `greg676:user:dynamic_mcu:1.0` (`ip_repo/dynamic_mcu_1.0/`)  
**Companion SDIO IP:** [greg676/dynamic-sdio](https://github.com/greg676/dynamic-sdio) (`greg676:user:dynamic_sdio:1.0`)  
**Reference Target:** First-batch Alchitry Pt V2 (`PT_ALPHA`, `xc7a100tfgg484-2`), Vivado 2025.2  

---

## 1. Overview & Design Philosophy

`dynamic-mcu` is a board-agnostic, reusable **Migen/LiteX + VexRiscv** SoC packaged as a native **Vivado 2025.2 IP Integrator block** (`greg676:user:dynamic_mcu:1.0`) with a 5-page configuration wizard.

- **No Vitis platform lock-in:** The SoC, memory map, CSRs, and DDR3 controller are defined in Python (`migen-soc/cores/dynamic_mcu_core.py`) and drop straight into any Vivado Block Design alongside standard AMD AXI IP (`axi_dma`, `axi_gpio`, `axi_iic`, `axi_quad_spi`, SmartConnect) and custom companion IP (`dynamic_sdio`, audio TDM/I2S).
- **Strict board/core separation:** All board-specific pins, buffers, and XDC constraints live in the top-level wrapper (`migen-soc/targets/stage3_ptv2_ip/`), keeping `ip_repo/dynamic_mcu_1.0/` portable across the Alchitry Pt V2 and other AMD 7-series / Zynq / Kria boards.
- **Verified fallback ladder:** Earlier standalone stages (`stage0_minimal.py`, `stage1_ddr3.py`, `stage2_dma_jtag.py`) remain untouched as known-good fallbacks.
- **Standing hardware rules:** All Pt V2 board loads are **SRAM-only** (`openFPGALoader --write-sram`; never flash unless explicitly requested), and every image/app identifies itself on `led[0]` (`P19`) with N quick blinks followed by a 0.5 s off pause, repeating (Migen / `dynamic-mcu` uses N = 1).

---

## 2. Feature Matrix & 5-Page Vivado IP Configurator

Double-clicking `dynamic_mcu_0` in Vivado IP Integrator opens the 5-page `xgui` wizard (`ip_repo/dynamic_mcu_1.0/xgui/dynamic_mcu_v1_0.tcl`):

| Wizard Page | Parameters | Summary |
| --- | --- | --- |
| **1. Clock / Reset** | `SYS_CLK_FREQ_HZ` (default `100000000`) | `sys_clk` input and active-low `sys_rst_n`. Internal Series-7 PLL generates DDR3 `sys4x`, `sys4x_dqs` (90°), and 200 MHz `IDELAYCTRL` clocks. |
| **2. CPU and Debug JTAG** | `ENABLE_JTAG` | `VexRiscv_Debug` (RV32IM, L1 I/D cache, hardware debug). External JTAG (`TCK` oversampled by `sys_clk`) connects through a JTAG-to-Wishbone bridge (TAP ID `0x10001fff`). |
| **3. Memory / DDR3** | `ENABLE_DDR3` | LiteDRAM x16 DDR3 controller (256 MiB `MT41K128M16` @ 800 MT/s, 1:4 ratio, 16-byte DRAM word) + 8 KiB write-back L2 cache, 64 KiB ROM (LiteX BIOS), 32 KiB SRAM. |
| **4. AXI and DMA Interfaces** | `ENABLE_S_AXI_DDR`, `S_AXI_DDR_DATA_WIDTH` (64/128), `S_AXI_DDR_ID_WIDTH`, `ENABLE_M_AXI_DP`, `ENABLE_AXIS_DMA`, `ENABLE_COPY_DMA` | MicroBlaze-style optional bus ports: 64-bit AXI4 slave to DDR3, 32-bit AXI4-Lite peripheral master, 32-bit AXI4-Stream DMA, and internal DDR3-to-DDR3 `LiteDRAMCopyDMA` with hardware cycle counter. |
| **5. Peripherals** | `ENABLE_UART`, `ENABLE_GPIO`, `STAGE_ID` (default `8` = `1000`), `ENABLE_EXT_IRQ` | Mirrored 115200-baud UART (FTDI + CMSIS-DAP probe), 8-bit status LEDs (`leds[0]` LED ID: 1 quick 100 ms blink + 0.5 s off, repeating, `leds[1]` PLL lock, `leds[2]` DMA done, `leds[7:4]` CSR `leds_out`), and 8-bit active-high level `ext_irq[7:0]` (tied `0` if unconnected). |

---

## 3. Bus Architecture & System Memory Map

### CPU Address Map

| Region | Base Address | Size | Type | Description |
| --- | --- | --- | --- | --- |
| `rom` | `0x00000000` | 64 KiB | Cached | Boot ROM (LiteX BIOS, `serialboot`, DDR3 leveling & memtest) |
| `sram` | `0x10000000` | 32 KiB | Cached | Fast on-chip BRAM scratchpad |
| `main_ram` | `0x40000000` | 256 MiB | Cached (8 KiB L2) | DDR3 (`0x40000000–0x4FFFFFFF`), shared with `S_AXI_DDR` & internal DMAs |
| `m_axi_dp` | `0x80000000` | 64 MiB | IO (uncached) | `M_AXI_DP` AXI4-Lite master (presented on bus as `0x00000000–0x03FFFFFF`) |
| `csr` | `0xF0000000` | 64 KiB | IO (uncached) | Internal LiteX CSRs (32-bit aligned, big-endian multi-word ordering) |
| `vexriscv_debug` | `0xF00F0000` | 256 B | IO | VexRiscv JTAG debug module |

### Optional Bus Interfaces

- **`S_AXI_DDR` (64-bit AXI4 Slave):** Direct port on the LiteDRAM crossbar at `0x40000000–0x4FFFFFFF` (~763 MiB/s theoretical per direction @ 100 MHz). Fabric masters (AMD `axi_dma`, `dynamic_sdio`, future FT601 USB3) access DDR3 without touching the CPU.
- **`M_AXI_DP` (32-bit AXI4-Lite Master):** Maps CPU `0x80000000–0x83FFFFFF` to external AXI4-Lite peripherals through a SmartConnect.
- **`S_AXIS` / `M_AXIS` (32-bit AXI4-Stream DMA):** Single-channel stream-to-DDR3 (`axis_dma_writer`) and DDR3-to-stream (`axis_dma_reader`) directly on the LiteDRAM crossbar (supports one-shot and circular `loop` mode).
- **Internal `LiteDRAMCopyDMA`:** Dedicated read + write LiteDRAM crossbar ports connected by a 64-deep FIFO, with a 32-bit hardware `dma_cycles` counter (`0xF0001830`).
- **`ext_irq[7:0]`:** 8-bit active-high level-sensitive external interrupt bus aggregated by a LiteX `EventManager` onto **VexRiscv IRQ 2**.

---

## 4. Exact CSR Register Map & Interrupts

Ground-truth addresses from `ip_repo/dynamic_mcu_1.0/csr.csv`:

### Core CSR Blocks

| Block | Base | Registers (32-bit) |
| --- | --- | --- |
| `axis_dma` | `0xF0000000` | Writer: `base` (`+0x00`), `length` (`+0x04`), `enable` (`+0x08`), `done` (`+0x0C`, RO), `loop` (`+0x10`), `offset` (`+0x14`, RO)<br>Reader: `base` (`+0x18`), `length` (`+0x1C`), `enable` (`+0x20`), `done` (`+0x24`, RO), `loop` (`+0x28`), `offset` (`+0x2C`, RO) |
| `ctrl` | `0xF0000800` | `reset` (`+0x00`), `scratch` (`+0x04`), `bus_errors` (`+0x08`, RO) |
| `ddrphy` | `0xF0001000` | LiteDRAM PHY leveling/delay registers (managed by BIOS at boot) |
| `dma` | `0xF0001800` | `engine_reader_{base,length,enable,done,loop,offset}` (`+0x00..+0x14`)<br>`engine_writer_{base,length,enable,done,loop,offset}` (`+0x18..+0x2C`)<br>`dma_cycles` (`+0x30`, RO — `sys_clk` cycles of last copy) |
| `ext_irq` | `0xF0002000` | `ev_status` (`+0x00`, RO), `ev_pending` (`+0x04`, RW1C), `ev_enable` (`+0x08`, RW) |
| `identifier_mem` | `0xF0002800` | Null-terminated ASCII SoC ID (`"dynamic-mcu core stage 8"`), 1 byte per 32-bit word |
| `leds` | `0xF0003000` | `leds_out` (`+0x00`, RW, bits `[3:0]` drive `leds[7:4]`) |
| `sdram` | `0xF0003800` | LiteDRAM DFII init/control registers (managed by BIOS at boot) |
| `timer0` | `0xF0004000` | `load` (`+0x00`), `reload` (`+0x04`), `en` (`+0x08`), `update_value` (`+0x0C`), `value` (`+0x10`, RO), `ev_status` (`+0x14`), `ev_pending` (`+0x18`), `ev_enable` (`+0x1C`) |
| `uart` | `0xF0004800` | `rxtx` (`+0x00`), `txfull` (`+0x04`, RO), `rxempty` (`+0x08`, RO), `ev_status` (`+0x0C`), `ev_pending` (`+0x10`, bit 0=TX, bit 1=RX), `ev_enable` (`+0x14`), `txempty` (`+0x18`, RO), `rxfull` (`+0x1C`, RO) |

### VexRiscv Interrupt Assignments

| VexRiscv IRQ | Bit in `0xBC0` / `0xFC0` | Source |
| --- | --- | --- |
| `0` | `1 << 0` | `timer0` |
| `1` | `1 << 1` | `uart` |
| `2` | `1 << 2` | `ext_irq[7:0]` (active-high level; in Stage 3 `mcu_bd`, `ext_irq[0]` = `axi_dma_0/mm2s_introut`, `ext_irq[1]` = `axi_dma_0/s2mm_introut`) |

To enable interrupts in bare-metal firmware:
1. Enable peripheral/event bits (e.g., `dmcu_ext_irq_enable(0x03)`).
2. Unmask the VexRiscv IRQ line in custom CSR `0xBC0` (`dmcu_irq_setmask(1 << DMCU_IRQ_EXT)`).
3. Enable machine external interrupts in `mie` (bit 11) and global interrupts in `mstatus.MIE` (bit 3) via `dmcu_irq_global_enable()`.

---

## 5. Bare-Metal C SDK (`sdk/`)

### Directory Layout

```text
sdk/
├── Makefile                    # Builds ELF + raw BIN via Vitis 2025.2 RISC-V GCC
├── crt0.S                      # RV32IM startup, stack, BSS clear, mtvec trap handler
├── linker.ld                   # Links at DDR3 0x40000000 (stack at +16 MiB, 240 MiB free for DMA)
├── include/
│   ├── dynamic_mcu.h           # Core CSRs, UART, LEDs, Timer0, CopyDMA, AXIS DMA, ext_irq, cache flush
│   └── dynamic_periph.h        # Companion M_AXI_DP helpers: axi_gpio, axi_dma, dynamic_sdio
└── examples/
    └── hello_dma_irq.c         # Banner, 1 MiB CopyDMA benchmark, ext_irq setup, 4 Hz LED blink
```

### Important Programming Rules

- **DMA addressing:** Internal `LiteDRAMCopyDMA` and `axis_dma` base CSRs take **byte offsets from the start of DDR3** (`0x40000000` = offset `0`). The SDK helpers (`dmcu_dma_copy_start`, `dmcu_axis_*_start`) accept either CPU addresses (`>= 0x40000000`) or raw offsets and convert automatically. Transfer lengths must be **multiples of 16 bytes**.
- **External AXI DMA addressing:** External masters on `S_AXI_DDR` (AMD `axi_dma`, `dynamic_sdio`) use full CPU DDR3 addresses (`0x40000000–0x4FFFFFFF`).
- **Cache coherency:** `main_ram` is cached by VexRiscv L1 D-cache and the 8 KiB write-back L2 cache. Always call `dmcu_cache_flush_all()` before a DMA reads CPU-written DDR3 buffers, and after a DMA writes buffers that the CPU will read.
- **UART RX FIFO pop:** After reading a byte from `DMCU_UART_RXTX`, write `DMCU_UART_EV_RX` (`0x2`) to `DMCU_UART_EV_PENDING` to advance the FIFO (handled automatically by `dmcu_uart_getc_nonblock()`).

### Building on `gj-007`

Always put `/usr/bin:/bin` ahead of Segger on `PATH`:

```bash
export PATH=/usr/bin:/bin:$PATH
cd ~/projects/dynamic-mcu/sdk
make
# Produces hello_dma_irq.elf and hello_dma_irq.bin (RV32IM + Zicsr, ilp32)
```

### Loading Firmware onto Pt V2 (SRAM-only workflow)

1. **Via LiteX `serialboot` (FTDI `/dev/ttyUSB1` or CMSIS-DAP `/dev/ttyACM0`):**
   At the `litex>` BIOS prompt (or automatically on reset), run:
   ```bash
   litex_term --speed 115200 --kernel hello_dma_irq.bin /dev/ttyUSB1
   ```
   Then type `serialboot` at `litex>` — the BIOS downloads `hello_dma_irq.bin` to `0x40000000` and jumps to `_start`.
2. **Via CMSIS-DAP JTAG (OpenOCD + GDB):**
   Connect OpenOCD to the CMSIS-DAP adapter at 1 MHz (TAP `0x10001fff`), halt VexRiscv, `load hello_dma_irq.elf`, and `continue`.

---

## 6. Companion AXI IP Ecosystem & Black Box Handoff

Keep `dynamic_mcu` clean and put board/product peripherals in the Vivado Block Design as companion AXI IP:

| Peripheral | Interface | Default Address / Path | Notes |
| --- | --- | --- | --- |
| **`dynamic_sdio_0`** (`greg676:user:dynamic_sdio:1.0`) | `M_AXI_DP` + `M_AXI_DMA -> S_AXI_DDR` + `irq -> ext_irq` | `0x80020000` (64 KiB) | Standalone repo [greg676/dynamic-sdio](https://github.com/greg676/dynamic-sdio). Real LiteX `litesdcard`, 4-bit SDR up to 50 MHz, direct DDR3 block DMA. Helpers in `dynamic_periph.h`. |
| **AMD `axi_dma_0`** | `M_AXI_DP` + `S_AXI_DDR` + `ext_irq[1:0]` | `0x80000000` | Reference Simple Mode DMA verified at 1 MiB loopback; also ideal for multitrack audio/DSP streams. |
| **AMD `axi_gpio_0`** | `M_AXI_DP` | `0x80010000` | Verified R/W `0x12345678`. |
| **Black Box / LOOM Standalone Peripherals** | `M_AXI_DP` + `S_AXIS`/`M_AXIS` + `S_AXI_DDR` + `ext_irq` | BD-assigned | `axi_iic` (CS42448 codec I2C), `axi_quad_spi` (ILI9341 display, XPT2046 touch, external MCU flash — kept off SDIO pins), CS42448 TDM RX/TX + L/R I2S cancellation mics -> DDR3. FT601 USB3 host link deferred cleanly onto `M_AXI_DP` + `S_AXI_DDR` later. |

---

## 7. Verified Pt V2 Hardware & Vivado 2025.2 Benchmarks

### Vivado 2025.2 Post-Route (`ptv2_stage3.xpr`, `mcu_bd`, with `ext_irq[7:0]`)

- **Timing:** **WNS +0.471 ns**, **WHS +0.036 ns**, **0 failing endpoints**
- **DRC & Routing:** **0 DRC errors**, 21,058 / 21,058 nets routed
- **Utilization (`xc7a100tfgg484-2`):** **11,478 LUTs** (18.10%), **11,278 Registers** (8.89%), **38.5 BRAM tiles**, **4 DSPs**
- **IP Integrity:** `ipx::check_integrity` = **0 errors**

### Measured Pt V2 Silicon Results (`PT_ALPHA`, SRAM-only load)

| Check | Measured Result |
| --- | --- |
| **Cold Boot & DDR3** | 1.2 s boot, symmetric read leveling `20+-06` (256 MiB @ 800 MT/s), 2 MiB boot memtest PASS |
| **CPU Direct DDR3** | **36.8 MiB/s** write / **48.7 MiB/s** read |
| **Internal `LiteDRAMCopyDMA` (16 MiB)** | `dma_cycles` = `3,391,329` (33.913 ms @ 100 MHz) → **471.79 MiB/s copy rate** (**943.58 MiB/s** total DDR3 bandwidth), CRC32 `14c43ac8` & `mem_cmp` PASS |
| **External AMD `axi_dma_0` (1 MiB loopback)** | `M_AXI_DP` (`0x80000000`) + `S_AXI_DDR` (`0x40000000`): `MM2S_DMASR` & `S2MM_DMASR` = `0x00001002` (Idle, IOC_Irq, 0 errors), CRC32 `aad233c6` & `mem_cmp` PASS |
| **`M_AXI_DP` -> `axi_gpio_0` (`0x80010000`)** | Wrote and read back `0x12345678` PASS |
| **Mirrored UARTs** | Bidirectional console verified on both FTDI `/dev/ttyUSB1` and CMSIS-DAP `/dev/ttyACM0` |
| **CMSIS-DAP JTAG (1 MHz)** | Detected TAP `0x10001fff`, live JTAG-to-Wishbone read of `leds_out` = `0x00000008` |
| **DDR3 Audio Headroom** | 256 MiB holds ~22.7 min of mono or ~85 s of 16-track uncompressed 24-bit/48 kHz (32-bit packed) audio; `S_AXI_DDR` (~763 MiB/s/dir) easily carries multitrack TDM + L/R I2S mics + 50 MHz SDIO + future FT601 USB3 simultaneously |
