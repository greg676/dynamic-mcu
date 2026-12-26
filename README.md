# dynamic-mcu

Two parallel paths for a small MCU + DDR3 + DMA experiment on the first-batch Alchitry Pt V2 (PT_ALPHA, xc7a100tfgg484-2):

1. Migen/LiteX + VexRiscv (migen-soc/) — the SoC is Python, so the memory map, CSRs, and peripherals can be changed and rebuilt without a block-design GUI.
2. Vivado block-design baseline (baseline-vivado/) — Gregory's reference design, kept for comparison.

Vitis is not used.

## Roadmap

| Stage | Scope | Status |
| --- | --- | --- |
| 0 | Minimal VexRiscv, UART, BRAM only, fast heartbeat LED, CSR LEDs, csr.csv | verified on Pt V2 hardware (SRAM load): litex> BIOS, BRAM memtest OK |
| 1 | LiteDRAM DDR3 + memory test | verified on Pt V2 hardware (SRAM load): 256 MiB DDR3 @ 800 MT/s, symmetric read leveling `20+-06`, 1 MiB & 16 MiB memtests OK, 37.0 MiB/s W / 48.7 MiB/s R |
| 2 | LiteDRAM copy DMA + external CMSIS-DAP JTAG + mirrored probe UART | verified on Pt V2 hardware (`stage2_dma_jtag.py` v7): 16 MiB `LiteDRAMCopyDMA` copy verified with fresh pre-fill & matching CRC32 `176f681e`, bidirectional CMSIS-DAP probe UART `/dev/ttyACM0`, CMSIS-DAP JTAG TAP `0x10001fff` @ 1 MHz + live JTAG-to-Wishbone read of `leds_out` |
| 3 | Reusable board-agnostic MCU core with optional MicroBlaze-style AXI interfaces (`S_AXI_DDR`, `M_AXI_DP`, `S_AXIS`/`M_AXIS`) + packaged Vivado 2025.2 IP catalog block & configuration wizard | verified on Pt V2 hardware (SRAM load): packaged `greg676:user:dynamic_mcu:1.0`, `STAGE_ID` `1000`, internal 16 MiB copy DMA 471.79 MiB/s, external AMD `axi_dma_0` 1 MiB loopback, `axi_gpio_0`, both UARTs, CMSIS-DAP JTAG |

Board tests are SRAM-load only. Nothing in this repo programs flash.

## Verified Pt V2 pins

From `~/Desktop/designs/ptv2/alchitry.xdc` and upstream litex-boards `alchitry_pt_v2`:

| Signal | Pin | IOSTANDARD | Stage 0 use |
| --- | --- | --- | --- |
| clk 100 MHz | W19 | LVCMOS33 | clk100 |
| rst_n (active low) | N15 | LVCMOS33 | cpu_reset_n |
| usb_tx (FPGA -> host) | AA21 | LVCMOS33 | serial.tx, FTDI USB serial `/dev/ttyUSB1` |
| usb_rx (host -> FPGA) | AA20 | LVCMOS33 | serial.rx, FTDI USB serial `/dev/ttyUSB1` |
| led[0] | P19 | LVCMOS33 | hardware heartbeat, ~11.9 Hz blink |
| led[1] | P20 | LVCMOS33 | hardware heartbeat, ~11.9 Hz blink |
| led[2] | T21 | LVCMOS33 | hardware heartbeat, ~11.9 Hz blink |
| led[3] | R19 | LVCMOS33 | hardware heartbeat, ~11.9 Hz blink |
| led[4] | V22 | LVCMOS33 | CSR LED 0 (LedChaser) |
| led[5] | U21 | LVCMOS33 | CSR LED 1 (LedChaser) |
| led[6] | T20 | LVCMOS33 | CSR LED 2 (LedChaser) |
| led[7] | W20 | LVCMOS33 | CSR LED 3 (LedChaser) |
| JTAG TCK / TDI / TDO / TMS (Bank C `J6`, native connector order) | Y3 / AA3 / AA1 / AB1 | LVCMOS33 | connector pins only; Stage 2 v7 uses the odd/even-mirrored Br Wide mapping (see Stage 2) |

F19 (`t_rx`) and B15 (`t_tx`) are the touch UART, not the USB console. E13, E14, D14, T5, and U5 are touch-header pins, not the onboard LEDs.

## LED rule

Any image we run must blink an LED at a clearly different rate from the NeoRV32 bootloader (about 1 Hz).

- P19, P20, T21, R19 (onboard led[0..3]): free-running hardware heartbeat. counter[22] at 100 MHz toggles at about 23.8 Hz, so the full on/off blink is about 11.9 Hz. It runs even if the CPU is stuck.
- V22, U21, T20, W20 (onboard led[4..7]): LiteX LedChaser CSRs (`leds_out` at 0xf0001000). Until firmware writes that CSR they chase; a write switches them to direct CPU control.

## Shared Pt V2 LED convention

Aligned with PVLA so both projects can be told apart on the same board:

| LED | Pin | Meaning |
| --- | --- | --- |
| led[0] | P19 | LED ID: N quick blinks (100 ms on, 100 ms off between blinks) + 0.5 s off, repeating. Migen / dynamic-mcu uses N = 1 (100 ms on, 500 ms off). Stage 3 onward; Stage 2 keeps its 15 Hz heartbeat. |
| led[1..3] | P20, T21, R19 | live status: PLL lock / DMA done / spare |
| led[4..7] | V22, U21, T20, W20 | 4-bit binary version/stage ID (`led[4]` LSB .. `led[7]` MSB) |

Stage 2 v7 boots with led[0] at 15.0 Hz and led[4..7] = `0111` (7).

## Build Stage 0 (gj-007)

    cd ~/projects/dynamic-mcu
    migen-soc/scripts/build_stage0.sh

Outputs (not committed):

- bitstream: migen-soc/build/stage0_minimal/gateware/alchitry_pt_v2.bit
- CSR map: migen-soc/build/stage0_minimal/csr.csv and csr.json

The LiteX venv at ~/litex-venv has an editable install that points at /tmp/litex, which is no longer present. The build script adds ~/litex-src to PYTHONPATH instead.

## Later SRAM load (not done yet)

When a load is approved, from the Jetson, SRAM only:

    openFPGALoader --fpga-part xc7a100tfgg484 --write-sram alchitry_pt_v2.bit

Do not flash. UART console is 115200 8N1.

## Stage 1: LiteDRAM DDR3

`migen-soc/targets/stage1_ddr3.py` keeps the Stage 0 CPU and console and replaces the 64 KiB BRAM main RAM with the on-board DDR3 through LiteDRAM:

- DDR3: MT41K128M16, x16, 256 MB, MAIN_RAM at 0x40000000 (size 0x10000000). Same part as litex-boards `alchitry_pt_v2`, Gregory's `litex_vexriscv_fullsoc_ptv2.py`, and the Pt V2 MIG notes.
- PHY: A7DDRPHY, 1:4, sys 100 MHz, sys4x 400 MHz, sys4x_dqs 400 MHz shifted 90 degrees, idelay 200 MHz, IDELAYCTRL.
- DDR3 pads are in `migen-soc/platform/alchitry_pt_v2.py` (`ddram`), matching litex-boards and the first-batch schematic. Bank 15 uses `INTERNAL_VREF 0.675`.
- `stage0_minimal.py` is unchanged and remains the known-good fallback.

Stage 1 LEDs:

| LED | Pin | Meaning |
| --- | --- | --- |
| led[0] | P19 | hardware heartbeat, ~11.9 Hz blink |
| led[1] | P20 | PLL locked (solid on when locked) |
| led[2] | T21 | reserved, off (LiteDRAM leveling runs in BIOS software, no hardware init-done flag) |
| led[3] | R19 | reserved, off |
| led[4..7] | V22, U21, T20, W20 | CSR LEDs (LedChaser), `leds_out` at 0xf0001800 |

Build Stage 1 (gj-007):

    cd ~/projects/dynamic-mcu
    migen-soc/scripts/build_stage1.sh

Outputs (not committed): `migen-soc/build/stage1_ddr3/gateware/alchitry_pt_v2.bit`, `csr.csv`, `csr.json`.

Vivado 2025.2 post-route: WNS +0.255 ns, TNS 0, WHS +0.081 ns, THS 0, 0 failing endpoints, 0 errors, 0 DRC errors. 4,299 LUTs (6.78%), 3,555 registers (2.80%), 29.5 BRAM tiles, 4 DSPs.

## Stage 2: LiteDRAM copy DMA + external CMSIS-DAP JTAG + probe UART

`migen-soc/targets/stage2_dma_jtag.py` keeps the Stage 1 DDR3 SoC and adds a DDR3-to-DDR3 copy DMA, an external CMSIS-DAP JTAG bridge to the VexRiscv debug bus (`0xf00f0000`), and a 115200 console mirrored onto the built-in FTDI UART (`AA21`/`AA20`) and a probe UART. Board-specific pins stay in `migen-soc/platform/alchitry_pt_v2.py`. Stage 0 and Stage 1 are unchanged fallbacks.

New files:

- `migen-soc/cores/litedram_dma.py` — `LiteDRAMCopyDMA`
- `migen-soc/cores/vexriscv_jtag_bridge.py` — JTAG TAP to Wishbone debug bridge (TCK oversampled by the 100 MHz sys clock)
- `migen-soc/targets/stage2_dma_jtag.py`
- `migen-soc/scripts/build_stage2.sh`

Hardware-proven Br Wide pinout. The Br Wide is mated to the Pt V2 **bottom-side** Bank C connector (`J6`), which mirrors every odd/even pin pair:

| Br Wide pin | FPGA pin | Signal |
| --- | --- | --- |
| A3 | AB1 | JTAG TCK |
| A4 | AA3 | JTAG TMS (pull-up) |
| A5 | AA1 | JTAG TDI (pull-up) |
| A6 | Y3 | JTAG TDO |
| A9 | D16 | probe UART, FPGA TX -> probe RX |
| A11 | E16 | probe UART, probe TX -> FPGA RX (pull-up) |

Build Stage 2 (gj-007):

    cd ~/projects/dynamic-mcu
    migen-soc/scripts/build_stage2.sh

Outputs (not committed): `migen-soc/build/stage2_dma_jtag/gateware/alchitry_pt_v2.bit`, `csr.csv`, `csr.json`.

CSR addresses (v7):

| CSR | Address |
| --- | --- |
| `dma_*` (reader/writer base, length, enable, done, loop, offset) | `0xf0001000`–`0xf000102c` |
| `leds_out` | `0xf0002000` |
| `pin_sense_level`, `pin_sense_toggled`, `pin_sense_clear` | `0xf0002800`–`0xf0002808` |

Vivado 2025.2 post-route (v7): WNS +0.225 ns, WHS +0.066 ns, 0 DRC errors, 5,895 LUTs, 4,412 registers, 32 BRAM tiles, 4 DSPs.

Hardware (SRAM load only): 16 MiB `LiteDRAMCopyDMA` copy verified after a fresh destination pre-fill, matching CRC32 `176f681e`. Bidirectional probe UART on `/dev/ttyACM0`. CMSIS-DAP JTAG found TAP `0x10001fff` at 1 MHz and completed a live JTAG-to-Wishbone read of `leds_out`.

## Stage 3: packaged Vivado IP and Pt V2 IP Integrator wrapper

Stage 3 packages the board-agnostic MCU core as Vivado IP and instantiates it in a Pt V2 IP Integrator wrapper. Stage 0, Stage 1, and Stage 2 stay unchanged as fallbacks. Board pins stay in the wrapper and its XDC, not in the IP.

Packaged IP: `ip_repo/dynamic_mcu_1.0` (`greg676:user:dynamic_mcu:1.0`). The configuration wizard (`xgui/dynamic_mcu_v1_0.tcl`) has 5 pages: Clock / Reset, CPU and Debug JTAG, Memory / DDR3, AXI and DMA Interfaces, and Peripherals. `ipx::check_integrity` reported 0 errors.

MicroBlaze-style optional bus interfaces:

- `S_AXI_DDR`: 64-bit AXI4 slave on the LiteDRAM crossbar at `0x40000000` (256 MiB).
- `M_AXI_DP`: 32-bit AXI4-Lite master at `0x80000000` (64 MiB window).
- `S_AXIS` and `M_AXIS`: 32-bit AXI4-Stream DMA.
- Optional internal `LiteDRAMCopyDMA`, with a hardware `dma_cycles` counter at `0xf0001830`.
- `ext_irq[7:0]`: optional 8-bit active-high level-sensitive external interrupt bus (`ENABLE_EXT_IRQ` wizard toggle, `SENSITIVITY=LEVEL_HIGH`, `PortWidth=8`, default `driver_value=0` when unconnected). Exposed as a LiteX `EventManager` on VexRiscv IRQ 2 with CSRs `ext_irq_ev_status` (`0xf0002000`), `ext_irq_ev_pending` (`0xf0002004`), and `ext_irq_ev_enable` (`0xf0002008`). (`leds_out` is at `0xf0003000`.)

Pt V2 wrapper: `migen-soc/targets/stage3_ptv2_ip/` (`ptv2_stage3_top.v`, `ptv2_stage3.xdc`, `build_stage3_ptv2.tcl`). `STAGE_ID` = 8, so led[4..7] show `1000`. led[0] shows the LED ID for N = 1: one 100 ms blink, then 500 ms off, repeating (600 ms period), generated by `LedIdBlink` in `dynamic_mcu_core.py`. led[1..3] stay live status and led[4..7] stay the stage ID. `axi_dma_0/mm2s_introut` and `s2mm_introut` are wired into `dynamic_mcu_0/ext_irq[1:0]` via `xlconcat_0` (bits `[7:2]` tied 0). Companion 4-bit SDR SDIO IP lives in its own repo: [`greg676/dynamic-sdio`](https://github.com/greg676/dynamic-sdio).

Vivado 2025.2 post-route (with `ext_irq[7:0]`): WNS +0.471 ns, WHS +0.036 ns, 0 failing endpoints, 0 DRC errors, 11,478 LUTs (18.10%), 11,278 registers (8.89%), 38.5 BRAM tiles, 4 DSPs, 21,058/21,058 nets routed.

Vivado 2025.2 post-route (led[0] LED ID, N = 1): WNS +0.275 ns, WHS +0.036 ns, 0 failing endpoints, 0 DRC errors, 11,495 LUTs (18.13%), 11,282 registers (8.90%), 38.5 BRAM tiles, 4 DSPs, 21,113/21,113 nets routed. Simulation of `LedIdBlink` at 100 MHz: led[0] high for 10,000,000 cycles (100 ms), low for 50,000,000 cycles (500 ms), repeating. Not yet loaded on the Pt V2.

Hardware on the Pt V2 (`PT_ALPHA`, SRAM-only load of `ptv2_stage3_top.bit`):

- DDR3 read leveling `20+-06`, symmetric (256 MiB @ 800 MT/s). 2 MiB boot memtest OK (CPU 36.8 MiB/s write, 48.7 MiB/s read). `leds_out` (`0xf0002800`) = `0x08`.
- Both UARTs verified bidirectionally: `/dev/ttyUSB1` (FTDI) and `/dev/ttyACM0` (CMSIS-DAP probe).
- `M_AXI_DP` to `axi_gpio_0` (`0x80010000`): wrote and read back `0x12345678`. PASS.
- Internal `LiteDRAMCopyDMA`, 16 MiB, `0x41000000` -> `0x42000000`: `dma_cycles` = 3,391,329 (33.913 ms @ 100 MHz) = **471.79 MiB/s copy rate / 943.58 MiB/s total DDR3 bandwidth**. CRC32 `14c43ac8` and `mem_cmp` PASS.
- External AMD `axi_dma_0` Simple Mode loopback, 1 MiB, `0x43000000` -> `0x44000000`, via `M_AXI_DP` (`0x80000000`) and `S_AXI_DDR` (`0x40000000`): `MM2S_DMASR` and `S2MM_DMASR` = `0x00001002` (Idle, IOC_Irq, 0 errors). CRC32 `aad233c6` and `mem_cmp` PASS.
- CMSIS-DAP JTAG at 1 MHz: TAP `0x10001fff`, live JTAG-to-Wishbone read of `0xf0002800` = `0x00000008`.

Package the IP, then build the Pt V2 wrapper (gj-007). Neither step programs the FPGA:

    cd ~/projects/dynamic-mcu
    export PYTHONPATH="/home/greg-jack/litex-venv/lib/python3.12/site-packages:/home/greg-jack/litex-src/migen:/home/greg-jack/litex-src/litex:/home/greg-jack/litex-src/litex-boards:/home/greg-jack/litex-src/litedram:/home/greg-jack/litex-src/pythondata-cpu-vexriscv:/home/greg-jack/litex-src/pythondata-software-picolibc:/home/greg-jack/litex-src/pythondata-software-compiler_rt"
    /usr/bin/python3.12 migen-soc/scripts/package_vivado_ip.py
    ./migen-soc/scripts/build_stage3.sh

Outputs (not committed): `migen-soc/build/stage3_ptv2_ip/ptv2_stage3_top.bit`. The packaged IP sources under `ip_repo/dynamic_mcu_1.0/` are committed.

## Bare-Metal C SDK & Feature Reference

A compiler-verified bare-metal RV32IM C SDK lives in `sdk/` (`dynamic_mcu.h`, `dynamic_periph.h`, `crt0.S`, `linker.ld`, `examples/hello_dma_irq.c`, `Makefile`), with full architecture, configurator, CSR map, interrupt, and companion-IP documentation in [`docs/SDK.md`](docs/SDK.md).

    cd ~/projects/dynamic-mcu/sdk
    PATH=/usr/bin:/bin:$PATH make
