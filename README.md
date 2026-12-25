# dynamic-mcu

Two parallel paths for a small MCU + DDR3 + DMA experiment on the first-batch Alchitry Pt V2 (PT_ALPHA, xc7a100tfgg484-2):

1. Migen/LiteX + VexRiscv (migen-soc/) — the SoC is Python, so the memory map, CSRs, and peripherals can be changed and rebuilt without a block-design GUI.
2. Vivado block-design baseline (baseline-vivado/) — Gregory's reference design, kept for comparison.

Vitis is not used.

## Roadmap

| Stage | Scope | Status |
| --- | --- | --- |
| 0 | Minimal VexRiscv, UART, BRAM only, fast heartbeat LED, CSR LEDs, csr.csv | verified on Pt V2 hardware (SRAM load): litex> BIOS, BRAM memtest OK |
| 1 | LiteDRAM DDR3 + memory test | built, timing met (see Stage 1 below) |
| 2 | DMA + external CMSIS-DAP JTAG (TCK=Y3, TDI=AA3, TDO=AA1, TMS=AB1) | not started |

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
| JTAG TCK / TDI / TDO / TMS | Y3 / AA3 / AA1 / AB1 | LVCMOS33 | documented, Stage 2 |

F19 (`t_rx`) and B15 (`t_tx`) are the touch UART, not the USB console. E13, E14, D14, T5, and U5 are touch-header pins, not the onboard LEDs.

## LED rule

Any image we run must blink an LED at a clearly different rate from the NeoRV32 bootloader (about 1 Hz).

- P19, P20, T21, R19 (onboard led[0..3]): free-running hardware heartbeat. counter[22] at 100 MHz toggles at about 23.8 Hz, so the full on/off blink is about 11.9 Hz. It runs even if the CPU is stuck.
- V22, U21, T20, W20 (onboard led[4..7]): LiteX LedChaser CSRs (`leds_out` at 0xf0001000). Until firmware writes that CSR they chase; a write switches them to direct CPU control.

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
