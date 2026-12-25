#!/usr/bin/env python3
"""Stage 0: minimal LiteX + VexRiscv SoC for Alchitry Pt V2.

BRAM only, no DDR3:
  integrated ROM      64 KiB  (LiteX BIOS)
  integrated SRAM      32 KiB
  integrated main RAM  64 KiB
Boots to the litex> BIOS prompt over UART at 115200 baud.

LEDs (Pt V2 onboard led[0..7]):
  P19, P20, T21, R19  hardware heartbeat on led[0..3]. counter[22] at 100 MHz
       toggles at about 23.8 Hz, so the LEDs complete an on/off blink about
       11.9 Hz. Independent of the CPU, and clearly faster than the NeoRV32
       bootloader blink (about 1 Hz).
  V22, U21, T20, W20  CSR LEDs on led[4..7] (LedChaser)
"""

import argparse
import os
import sys

from migen import Signal, Cat, ClockDomain

from litex.gen import LiteXModule
from litex.soc.cores.clock import S7PLL
from litex.soc.cores.led import LedChaser
from litex.soc.integration.soc import SoCCore, soc_core_args, soc_core_argdict
from litex.soc.integration.builder import Builder, builder_args, builder_argdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "platform"))
import alchitry_pt_v2  # noqa: E402


class CRG(LiteXModule):
    def __init__(self, platform, sys_clk_freq):
        self.rst = Signal()
        self.cd_sys = ClockDomain()

        clk100 = platform.request("clk100")
        self.pll = pll = S7PLL(speedgrade=-2)
        # cpu_reset_n is active low.
        self.comb += pll.reset.eq(~platform.request("cpu_reset_n") | self.rst)
        pll.register_clkin(clk100, 100e6)
        pll.create_clkout(self.cd_sys, sys_clk_freq)


class Heartbeat(LiteXModule):
    """Free-running blinker. Independent of the CPU."""

    def __init__(self, pads, bit=22):
        counter = Signal(bit + 1)
        self.sync += counter.eq(counter + 1)
        self.comb += pads.eq(counter[bit])


class Stage0SoC(SoCCore):
    def __init__(self, sys_clk_freq=100e6, **kwargs):
        platform = alchitry_pt_v2.Platform()
        self.crg = CRG(platform, sys_clk_freq)

        SoCCore.__init__(
            self,
            platform,
            sys_clk_freq,
            ident="dynamic-mcu Stage 0 on Alchitry Pt V2",
            **kwargs,
        )

        # FPGA-alive heartbeat on onboard led[0..3]: P19, P20, T21, R19.
        self.heartbeat = Heartbeat(
            Cat(*[platform.request("user_led", i) for i in range(4)]),
            bit=22,
        )

        # CPU-controllable LEDs on onboard led[4..7]: V22, U21, T20, W20.
        self.leds = LedChaser(
            pads=Cat(*[platform.request("user_led", i) for i in range(4, 8)]),
            sys_clk_freq=sys_clk_freq,
        )


def main():
    parser = argparse.ArgumentParser(description="dynamic-mcu Stage 0 minimal SoC")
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

    # Stage 0 sizes, unless overridden on the command line.
    if "--integrated-rom-size" not in sys.argv:
        soc_kwargs["integrated_rom_size"] = 0x10000
    if "--integrated-sram-size" not in sys.argv:
        soc_kwargs["integrated_sram_size"] = 0x8000
    if not soc_kwargs.get("integrated_main_ram_size"):
        soc_kwargs["integrated_main_ram_size"] = 0x10000
    if not soc_kwargs.get("uart_baudrate"):
        soc_kwargs["uart_baudrate"] = 115200

    soc = Stage0SoC(sys_clk_freq=args.sys_clk_freq, **soc_kwargs)

    builder_kwargs = builder_argdict(args)
    if not builder_kwargs.get("output_dir"):
        builder_kwargs["output_dir"] = os.path.join(
            os.path.dirname(HERE), "build", "stage0_minimal"
        )
    builder = Builder(soc, **builder_kwargs)
    builder.build(run=args.build)


if __name__ == "__main__":
    main()
