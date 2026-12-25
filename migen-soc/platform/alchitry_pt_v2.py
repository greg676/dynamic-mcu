#!/usr/bin/env python3
"""Alchitry Pt V2 (first batch, PT_ALPHA, xc7a100tfgg484-2) platform.

Pin source: Gregory's verified NeoRV32 constraints
  ~/Desktop/LA_zynq/vivado_neorv32/platforms/alchitry-platinum-v2/constraints/ptv2_basic.xdc

Convention note:
  Upstream litex-boards alchitry_pt_v2, and the older local LiteX prototypes under
  ~/Desktop/designs, put the FTDI console on AA21 (tx) / AA20 (rx) and label
  F19/B15 as a touch UART. The NeoRV32 bootloader console that answered on the
  Jetson uses uart0_rxd_i = F19 and uart0_txd_o = B15, so this platform uses
  those pins for serial.
"""

from litex.build.generic_platform import Pins, Subsignal, IOStandard
from litex.build.xilinx import Xilinx7SeriesPlatform


_io = [
    # 100 MHz oscillator.
    ("clk100", 0, Pins("W19"), IOStandard("LVCMOS33")),

    # Active-low reset.
    ("cpu_reset_n", 0, Pins("N15"), IOStandard("LVCMOS33")),

    # Console UART. tx = FPGA -> host, rx = host -> FPGA.
    ("serial", 0,
        Subsignal("tx", Pins("B15")),  # uart0_txd_o
        Subsignal("rx", Pins("F19")),  # uart0_rxd_i
        IOStandard("LVCMOS33"),
    ),

    # GPIO outputs driven as LEDs by the NeoRV32 design.
    # 0 = E13 heartbeat, 1 = E14 CSR LED, 2 = D14 CSR LED.
    ("user_led", 0, Pins("E13"), IOStandard("LVCMOS33")),
    ("user_led", 1, Pins("E14"), IOStandard("LVCMOS33")),
    ("user_led", 2, Pins("D14"), IOStandard("LVCMOS33")),
    ("user_led", 3, Pins("T5"),  IOStandard("LVCMOS33")),
    ("user_led", 4, Pins("U5"),  IOStandard("LVCMOS33")),

    # External CMSIS-DAP JTAG, reserved for Stage 2.
    # Not requested by Stage 0, so these pins are not placed in the bitstream.
    ("jtag", 0,
        Subsignal("tck", Pins("Y3")),
        Subsignal("tdi", Pins("AA3")),
        Subsignal("tdo", Pins("AA1")),
        Subsignal("tms", Pins("AB1")),
        IOStandard("LVCMOS33"),
    ),
]


class Platform(Xilinx7SeriesPlatform):
    default_clk_name = "clk100"
    default_clk_period = 1e9 / 100e6

    def __init__(self, toolchain="vivado"):
        Xilinx7SeriesPlatform.__init__(
            self, "xc7a100t-fgg484-2", _io, toolchain=toolchain
        )
        self.toolchain.bitstream_commands = [
            "set_property BITSTREAM.GENERAL.COMPRESS TRUE [current_design]",
            "set_property CONFIG_VOLTAGE 3.3 [current_design]",
            "set_property CFGBVS VCCO [current_design]",
        ]

    def do_finalize(self, fragment):
        Xilinx7SeriesPlatform.do_finalize(self, fragment)
        self.add_period_constraint(
            self.lookup_request("clk100", loose=True), 1e9 / 100e6
        )
