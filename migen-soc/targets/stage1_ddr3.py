#!/usr/bin/env python3
"""Stage 1: LiteX + VexRiscv SoC with LiteDRAM DDR3 for Alchitry Pt V2.

Memory:
  integrated ROM      64 KiB  (LiteX BIOS)
  integrated SRAM      32 KiB
  integrated main RAM   0     (MAIN_RAM is the 256 MB DDR3 via LiteDRAM)
  DDR3                256 MB  MT41K128M16 x16, A7DDRPHY, sys clock 100 MHz

The board wrapper (pins, DDR3 pads, CRG) lives here and in
platform/alchitry_pt_v2.py. The SoC itself is plain LiteX/LiteDRAM so the
generated Verilog can later be packaged as a Vivado IP.

LEDs (Pt V2 onboard led[0..7]):
  led[0] P19  pure hardware heartbeat, counter[22] at 100 MHz (~11.9 Hz blink)
  led[1] P20  PLL locked
  led[2] T21  reserved (LiteDRAM leveling is done by the BIOS in software,
              so there is no hardware "DDR3 init done" flag to show)
  led[3] R19  reserved
  led[4..7] V22, U21, T20, W20  CSR LEDs (LedChaser)
"""

import argparse
import os
import sys

from migen import Signal, Cat, ClockDomain

from litex.gen import LiteXModule
from litex.soc.cores.clock import S7PLL, S7IDELAYCTRL
from litex.soc.cores.led import LedChaser
from litex.soc.integration.soc import SoCCore, soc_core_args, soc_core_argdict
from litex.soc.integration.builder import Builder, builder_args, builder_argdict

from litedram.modules import MT41K128M16
from litedram.phy import s7ddrphy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "platform"))
import alchitry_pt_v2  # noqa: E402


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
    """Free-running 1-bit blinker on one LED. Independent of the CPU."""

    def __init__(self, pad, bit=22):
        counter = Signal(bit + 1)
        self.sync += counter.eq(counter + 1)
        self.comb += pad.eq(counter[bit])


class Stage1SoC(SoCCore):
    def __init__(self, sys_clk_freq=100e6, **kwargs):
        platform = alchitry_pt_v2.Platform()
        self.crg = CRG(platform, sys_clk_freq)

        SoCCore.__init__(
            self,
            platform,
            sys_clk_freq,
            ident="dynamic-mcu Stage 1 DDR3 on Alchitry Pt V2",
            **kwargs,
        )

        # DDR3 SDRAM -----------------------------------------------------------------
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

        # LEDs -----------------------------------------------------------------------
        self.heartbeat = Heartbeat(platform.request("user_led", 0), bit=22)
        self.comb += platform.request("user_led", 1).eq(self.crg.pll.locked)
        # led[2] and led[3] stay reserved (undriven outputs are not created;
        # request them and drive 0 so the pins are defined).
        self.comb += platform.request("user_led", 2).eq(0)
        self.comb += platform.request("user_led", 3).eq(0)

        self.leds = LedChaser(
            pads=Cat(*[platform.request("user_led", i) for i in range(4, 8)]),
            sys_clk_freq=sys_clk_freq,
        )


def main():
    parser = argparse.ArgumentParser(description="dynamic-mcu Stage 1 DDR3 SoC")
    parser.add_argument("--build", action="store_true", help="Run the Vivado build")
    parser.add_argument("--sys-clk-freq", default=100e6, type=float)
    builder_args(parser)
    soc_core_args(parser)
    args = parser.parse_args()

    soc_kwargs = soc_core_argdict(args)
    if not soc_kwargs.get("cpu_type"):
        soc_kwargs["cpu_type"] = "vexriscv"
    if soc_kwargs.get("cpu_variant") is None:
        soc_kwargs["cpu_variant"] = "standard"

    if "--integrated-rom-size" not in sys.argv:
        soc_kwargs["integrated_rom_size"] = 0x10000
    if "--integrated-sram-size" not in sys.argv:
        soc_kwargs["integrated_sram_size"] = 0x8000
    # MAIN_RAM must be the DDR3, never BRAM.
    soc_kwargs["integrated_main_ram_size"] = 0
    if not soc_kwargs.get("uart_baudrate"):
        soc_kwargs["uart_baudrate"] = 115200

    soc = Stage1SoC(sys_clk_freq=args.sys_clk_freq, **soc_kwargs)

    builder_kwargs = builder_argdict(args)
    if not builder_kwargs.get("output_dir"):
        builder_kwargs["output_dir"] = os.path.join(
            os.path.dirname(HERE), "build", "stage1_ddr3"
        )
    builder = Builder(soc, **builder_kwargs)
    builder.build(run=args.build)


if __name__ == "__main__":
    main()
