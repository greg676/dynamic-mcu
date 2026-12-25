# dynamic-mcu

Two parallel paths for a small MCU + DDR3 + DMA experiment on the first-batch Alchitry Pt V2 (PT_ALPHA, xc7a100tfgg484-2):

1. Migen/LiteX + VexRiscv (migen-soc/) — the SoC is Python, so the memory map, CSRs, and peripherals can be changed and rebuilt without a block-design GUI.
2. Vivado block-design baseline (baseline-vivado/) — Gregory's reference design, kept for comparison.

Vitis is not used.

## Roadmap

| Stage | Scope | Status |
| --- | --- | --- |
| 0 | Minimal VexRiscv, UART, BRAM only, fast heartbeat LED, CSR LEDs, csr.csv | pinout corrected to onboard LEDs and USB serial |
| 1 | LiteDRAM DDR3 + memory test | not started |
| 2 | DMA + external CMSIS-DAP JTAG (TCK=Y3, TDI=AA3, TDO=AA1, TMS=AB1) | not started |

Stage 0 is SRAM-load only when it is eventually tested. Nothing in this repo programs flash.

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
