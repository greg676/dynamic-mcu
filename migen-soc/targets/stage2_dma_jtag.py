#!/usr/bin/env python3
"""Stage 2: Stage 1 DDR3 SoC + LiteDRAM copy DMA + external CMSIS-DAP JTAG debug.

Memory (same as Stage 1):
  integrated ROM      64 KiB  (LiteX BIOS)
  integrated SRAM      32 KiB
  DDR3                256 MB  MT41K128M16 x16, MAIN_RAM at 0x40000000

Added in Stage 2:
  CPU        VexRiscv standard+debug (DebugPlugin, debug bus at 0xf00f0000)
  JTAG       cores/vexriscv_jtag_bridge.py on external CMSIS-DAP pins on the
             Br Wide mated to the Pt V2 BOTTOM-side Bank C connector (J6).
             The Br Wide mates upside-down, so odd/even pin pairs are mirrored.
             Hardware-proven mapping (platform resource "jtag_br_bank_c"):
             A3 TCK=AB1 (J6 pin 4), A4 TMS=AA3 (J6 pin 3),
             A5 TDI=AA1 (J6 pin 6), A6 TDO=Y3 (J6 pin 5).
             TCK is oversampled by sys_clk, not used as a clock.
  UART       115200 console mirrored to the built-in FTDI serial
             (tx=AA21, rx=AA20) and the Br Wide Bank C probe UART
             (A9 tx=D16 / J6 pin 10, A11 rx=E16 / J6 pin 12,
             platform resource "probe_serial_br_bank_c").
  DMA        cores/litedram_dma.py: DDR3 -> DDR3 copy, CSR controlled.

Board-specific I/O stays in platform/alchitry_pt_v2.py and the CRG below.

LEDs (Pt V2 onboard led[0..7]), shared Pt V2 convention with PVLA:
  led[0] P19  branch heartbeat: 15.0 Hz for Migen/dynamic-mcu (PVLA uses 5 Hz).
              Free-running, toggles every 3,333,333 cycles of the 100 MHz clock,
              independent of the CPU.
  led[1] P20  PLL locked
  led[2] T21  DMA writer done
  led[3] R19  spare (off)
  led[4..7] V22, U21, T20, W20  4-bit binary version/stage ID, static on boot.
              led[4] = bit 0 (LSB) .. led[7] = bit 3 (MSB).
              Stage 2 v7, Br Wide on bottom-side Bank C (J6) with the
              hardware-proven odd/even-mirrored pinout, boots to
              7 = 0b0111 (led[4]/V22 + led[5]/U21 + led[6]/T20 ON, led[7]/W20 OFF),
              no chasing. Earlier builds:
              6 = 0b0110 (Bank C v5 pins + pin_sense), 5 = 0b0101 (Bank C, unmirrored),
              4 = 0b0100 (Bank A, probe UART A10/A11), 3 = 0b0011 (Bank A, probe
              UART A9/A10), 2 = 0b0010 (Bank C native JTAG pin order).
              CSR leds_out (4-bit RW, reset=7) lets software read back/override.
"""

import argparse
import os
import sys

from migen import Signal, Cat, ClockDomain, If, Record
from migen.genlib.cdc import MultiReg

from litex.gen import LiteXModule
from litex.soc.cores.clock import S7PLL, S7IDELAYCTRL
from litex.soc.interconnect.csr import CSRStorage, CSRStatus
from litex.soc.integration.soc import SoCCore, soc_core_args, soc_core_argdict
from litex.soc.integration.builder import Builder, builder_args, builder_argdict

from litedram.modules import MT41K128M16
from litedram.phy import s7ddrphy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "platform"))
sys.path.insert(0, os.path.join(HERE, "..", "cores"))
import alchitry_pt_v2  # noqa: E402
from litedram_dma import LiteDRAMCopyDMA  # noqa: E402
from vexriscv_jtag_bridge import VexRiscvJTAGBridge  # noqa: E402

STAGE_ID = 7  # version/stage ID shown on led[4..7] (led[4] = LSB); 7 = Bank C (J6) odd/even-mirrored, hardware-proven pins
HEARTBEAT_TOGGLE_CYCLES = 3_333_333  # 100 MHz / (2 * 3,333,333) = 15.000 Hz blink


class CRG(LiteXModule):
    """Board clocking: sys, sys4x, sys4x_dqs (90 deg), idelay 200 MHz."""

    def __init__(self, platform, sys_clk_freq):
        self.rst = Signal()
        self.cd_sys = ClockDomain()
        self.cd_sys4x = ClockDomain()
        self.cd_sys4x_dqs = ClockDomain()
        self.cd_idelay = ClockDomain()

        clk100 = platform.request("clk100")
        self.pll = pll = S7PLL(speedgrade=-2)
        # cpu_reset_n is active low.
        self.comb += pll.reset.eq(~platform.request("cpu_reset_n") | self.rst)
        pll.register_clkin(clk100, 100e6)
        pll.create_clkout(self.cd_sys, sys_clk_freq)
        pll.create_clkout(self.cd_sys4x, 4 * sys_clk_freq)
        pll.create_clkout(self.cd_sys4x_dqs, 4 * sys_clk_freq, phase=90)
        pll.create_clkout(self.cd_idelay, 200e6)
        platform.add_false_path_constraints(self.cd_sys.clk, pll.clkin)

        self.idelayctrl = S7IDELAYCTRL(self.cd_idelay)


class Heartbeat(LiteXModule):
    """Free-running blinker on one LED. Independent of the CPU.

    Toggles the LED every `toggle_cycles` clock cycles, so the full on/off
    blink rate is clk_freq / (2 * toggle_cycles).
    """

    def __init__(self, pad, toggle_cycles=HEARTBEAT_TOGGLE_CYCLES):
        counter = Signal(max=toggle_cycles)
        led = Signal()
        self.sync += [
            If(
                counter == (toggle_cycles - 1),
                counter.eq(0),
                led.eq(~led),
            ).Else(
                counter.eq(counter + 1),
            )
        ]
        self.comb += pad.eq(led)


class VersionLEDs(LiteXModule):
    """Static 4-bit version/stage ID on led[4..7], pads[0] = LSB.

    Boots to `reset` with no animation. CSR `out` (RW) reads back or overrides.
    """

    def __init__(self, pads, reset=STAGE_ID):
        self.out = CSRStorage(4, reset=reset, name="out", description="Version/stage ID on led[4..7] (bit 0 = led[4]).")
        self.comb += pads.eq(self.out.storage)


class PinSense(LiteXModule):
    """Diagnostic: live level + sticky 'has toggled' flag for a list of pins.

    Each pin is synchronized into the sys clock domain with MultiReg.
    CSR clear: write any value to reset the sticky toggle flags.
    """

    def __init__(self, pins):
        n = len(pins)
        cur = Signal(n)
        prev = Signal(n)
        sticky = Signal(n)
        for i, sig in enumerate(pins):
            self.specials += MultiReg(sig, cur[i])

        self.level = CSRStatus(n, description="Live synchronized logic level of Bank C pads [probe_rx(A11),tdo(A6),tdi(A5),tms(A4),tck(A3)]")
        self.toggled = CSRStatus(n, description="Sticky toggle flags (1 if pin changed since last clear)")
        self.clear = CSRStorage(1, description="Write any value to clear sticky toggle flags")

        self.sync += prev.eq(cur)
        self.sync += If(self.clear.re, sticky.eq(0)).Else(sticky.eq(sticky | (cur ^ prev)))
        self.comb += [
            self.level.status.eq(cur),
            self.toggled.status.eq(sticky),
        ]


class Stage2SoC(SoCCore):
    def __init__(self, sys_clk_freq=100e6, with_dma=True, with_jtag=True, **kwargs):
        platform = alchitry_pt_v2.Platform()
        self.crg = CRG(platform, sys_clk_freq)

        # UART is added below so the console is mirrored onto both UARTs.
        kwargs["with_uart"] = False
        SoCCore.__init__(
            self,
            platform,
            sys_clk_freq,
            ident="dynamic-mcu Stage 2 DMA+JTAG on Alchitry Pt V2",
            **kwargs,
        )

        # Mirrored 115200 console --------------------------------------------------------
        # One UART core on virtual pads; TX goes to both the FTDI and the probe,
        # RX is the AND of both inputs (idle = 1, probe RX has PULLUP).
        uart_pads = Record([("tx", 1), ("rx", 1)])
        ftdi_serial = platform.request("serial")
        probe_serial = platform.request("probe_serial_br_bank_c")
        self.comb += [
            ftdi_serial.tx.eq(uart_pads.tx),
            probe_serial.tx.eq(uart_pads.tx),
            uart_pads.rx.eq(ftdi_serial.rx & probe_serial.rx),
        ]
        self.add_uart(
            name="uart",
            uart_name="serial",
            uart_pads=uart_pads,
            baudrate=int(kwargs.get("uart_baudrate") or 115200),
        )

        # DDR3 SDRAM (as Stage 1) ------------------------------------------------------
        if not self.integrated_main_ram_size:
            self.ddrphy = s7ddrphy.A7DDRPHY(
                platform.request("ddram"),
                memtype="DDR3",
                nphases=4,
                sys_clk_freq=sys_clk_freq,
                iodelay_clk_freq=200e6,
            )
            self.add_sdram(
                "sdram",
                phy=self.ddrphy,
                module=MT41K128M16(sys_clk_freq, "1:4"),
                l2_cache_size=kwargs.get("l2_size", 8192),
            )

        # DDR3 copy DMA ----------------------------------------------------------------
        if with_dma:
            self.dma = LiteDRAMCopyDMA(self.sdram)

        # External JTAG debug bridge ---------------------------------------------------
        if with_jtag:
            jtag_pads = platform.request("jtag_br_bank_c")
            self.jtag_bridge = VexRiscvJTAGBridge(jtag_pads)
            self.bus.add_master(name="jtag_debug", master=self.jtag_bridge.bus)

        # Bank C pin-sense diagnostic --------------------------------------------------
        # Odd/even-mirrored Bank C (J6) pads:
        # bit 0 A3/AB1 tck, bit 1 A4/AA3 tms, bit 2 A5/AA1 tdi, bit 3 A6/Y3 tdo (driven),
        # bit 4 A11/E16 probe rx.
        if with_jtag:
            self.pin_sense = PinSense([
                jtag_pads.tck,
                jtag_pads.tms,
                jtag_pads.tdi,
                jtag_pads.tdo,
                probe_serial.rx,
            ])

        # LEDs -------------------------------------------------------------------------
        self.heartbeat = Heartbeat(platform.request("user_led", 0), toggle_cycles=HEARTBEAT_TOGGLE_CYCLES)
        self.comb += platform.request("user_led", 1).eq(self.crg.pll.locked)
        if with_dma:
            self.comb += platform.request("user_led", 2).eq(self.dma.writer._done.status)
        else:
            self.comb += platform.request("user_led", 2).eq(0)
        self.comb += platform.request("user_led", 3).eq(0)

        self.leds = VersionLEDs(
            pads=Cat(*[platform.request("user_led", i) for i in range(4, 8)]),
            reset=STAGE_ID,
        )


def main():
    parser = argparse.ArgumentParser(description="dynamic-mcu Stage 2 DMA + JTAG SoC")
    parser.add_argument("--build", action="store_true", help="Run the Vivado build")
    parser.add_argument("--sys-clk-freq", default=100e6, type=float)
    builder_args(parser)
    soc_core_args(parser)
    args = parser.parse_args()

    soc_kwargs = soc_core_argdict(args)
    if not soc_kwargs.get("cpu_type"):
        soc_kwargs["cpu_type"] = "vexriscv"
    if soc_kwargs.get("cpu_variant") is None:
        soc_kwargs["cpu_variant"] = "standard+debug"

    if "--integrated-rom-size" not in sys.argv:
        soc_kwargs["integrated_rom_size"] = 0x10000
    if "--integrated-sram-size" not in sys.argv:
        soc_kwargs["integrated_sram_size"] = 0x8000
    # MAIN_RAM must be the DDR3, never BRAM.
    soc_kwargs["integrated_main_ram_size"] = 0
    if not soc_kwargs.get("uart_baudrate"):
        soc_kwargs["uart_baudrate"] = 115200

    soc = Stage2SoC(sys_clk_freq=args.sys_clk_freq, **soc_kwargs)

    builder_kwargs = builder_argdict(args)
    if not builder_kwargs.get("output_dir"):
        builder_kwargs["output_dir"] = os.path.join(
            os.path.dirname(HERE), "build", "stage2_dma_jtag"
        )
    builder = Builder(soc, **builder_kwargs)
    builder.build(run=args.build)


if __name__ == "__main__":
    main()
