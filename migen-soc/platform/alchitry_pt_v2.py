#!/usr/bin/env python3
"""Alchitry Pt V2 (first batch, PT_ALPHA, xc7a100tfgg484-2) platform.

Pin source: Gregory's Pt V2 board constraints
  ~/Desktop/designs/ptv2/alchitry.xdc
and upstream litex-boards platforms/alchitry_pt_v2.py.

The FTDI USB serial (/dev/ttyUSB1) is usb_tx = AA21 (FPGA -> host) and
usb_rx = AA20 (host -> FPGA). F19/B15 are the touch UART (t_rx/t_tx), not
the console. Onboard LEDs led[0..7] are P19, P20, T21, R19, V22, U21, T20, W20.
E13/E14/D14/T5/U5 are touch-header pins, not the onboard LEDs.
"""

from litex.build.generic_platform import Pins, Subsignal, IOStandard, Misc
from litex.build.xilinx import Xilinx7SeriesPlatform


_io = [
    # 100 MHz oscillator.
    ("clk100", 0, Pins("W19"), IOStandard("LVCMOS33")),

    # Active-low reset.
    ("cpu_reset_n", 0, Pins("N15"), IOStandard("LVCMOS33")),

    # FTDI USB serial console (/dev/ttyUSB1). tx = FPGA -> host, rx = host -> FPGA.
    ("serial", 0,
        Subsignal("tx", Pins("AA21")),  # usb_tx, FPGA -> host
        Subsignal("rx", Pins("AA20")),  # usb_rx, host -> FPGA
        IOStandard("LVCMOS33"),
    ),
    # Touch UART, NOT the console: t_tx = B15, t_rx = F19.

    # Pt V2 onboard LEDs led[0..7].
    ("user_led", 0, Pins("P19"), IOStandard("LVCMOS33")),
    ("user_led", 1, Pins("P20"), IOStandard("LVCMOS33")),
    ("user_led", 2, Pins("T21"), IOStandard("LVCMOS33")),
    ("user_led", 3, Pins("R19"), IOStandard("LVCMOS33")),
    ("user_led", 4, Pins("V22"), IOStandard("LVCMOS33")),
    ("user_led", 5, Pins("U21"), IOStandard("LVCMOS33")),
    ("user_led", 6, Pins("T20"), IOStandard("LVCMOS33")),
    ("user_led", 7, Pins("W20"), IOStandard("LVCMOS33")),

    # DDR3 SDRAM (256 MB, MT41K128M16 x16, bank 15).
    # Pins match upstream litex-boards platforms/alchitry_pt_v2.py and the
    # first-batch Pt V2 schematic (Alchitry Platinum Rev A, DDR3 sheet).
    # Gregory's alchitry.xdc has no DDR3 pins because MIG carries them itself.
    ("ddram", 0,
        Subsignal("a", Pins(
            "K14 M15 N18 K16 L14 K18 M13",   # a0 -> a6
            "L18 L13 M18 K13 L15 M16 L16"),  # a7 -> a13
            IOStandard("SSTL135")),
        Subsignal("ba",    Pins("K19 N20 M20"), IOStandard("SSTL135")),
        Subsignal("ras_n", Pins("L20"), IOStandard("SSTL135")),
        Subsignal("cas_n", Pins("N22"), IOStandard("SSTL135")),
        Subsignal("we_n",  Pins("L19"), IOStandard("SSTL135")),
        Subsignal("dm",    Pins("H22 G13"), IOStandard("SSTL135")),
        Subsignal("dq", Pins(
            "J22 M21 L21 J20 H20 G20 J21 H19",  # dq0 -> dq7
            "H13 G18 J15 H17 G15 G17 G16 H15"), # dq8 -> dq15
            IOStandard("SSTL135"),
            Misc("IN_TERM=UNTUNED_SPLIT_50")),
        Subsignal("dqs_p", Pins("K21 J14"),
            IOStandard("DIFF_SSTL135"),
            Misc("IN_TERM=UNTUNED_SPLIT_50")),
        Subsignal("dqs_n", Pins("K22 H14"),
            IOStandard("DIFF_SSTL135"),
            Misc("IN_TERM=UNTUNED_SPLIT_50")),
        Subsignal("clk_p",   Pins("K17"), IOStandard("DIFF_SSTL135")),
        Subsignal("clk_n",   Pins("J17"), IOStandard("DIFF_SSTL135")),
        Subsignal("cke",     Pins("M22"), IOStandard("SSTL135")),
        Subsignal("odt",     Pins("M17"), IOStandard("SSTL135")),
        Subsignal("cs_n",    Pins("N19"), IOStandard("SSTL135")),
        Subsignal("reset_n", Pins("J19"), IOStandard("SSTL135")),
        Misc("SLEW=FAST"),
    ),

    # External CMSIS-DAP JTAG, reserved for Stage 2.
    # Not requested by Stage 0, so these pins are not placed in the bitstream.
    ("jtag", 0,
        Subsignal("tck", Pins("Y3")),
        Subsignal("tdi", Pins("AA3")),
        Subsignal("tdo", Pins("AA1")),
        Subsignal("tms", Pins("AB1")),
        IOStandard("LVCMOS33"),
    ),

    # Bank A (Br Wide) external CMSIS-DAP JTAG, used by Stage 2 from the Bank A revision on.
    # Pt V2 Rev A schematic, Bank A connector J4 -> Br Wide header:
    #   A3 = AB22 (TCK), A4 = AB18 (TMS), A5 = AB21 (TDI), A6 = AA18 (TDO).
    # TMS/TDI pulled up so a disconnected probe cannot clock spurious shifts.
    ("jtag_bank_a", 0,
        Subsignal("tck", Pins("AB22")),
        Subsignal("tms", Pins("AB18"), Misc("PULLUP TRUE")),
        Subsignal("tdi", Pins("AB21"), Misc("PULLUP TRUE")),
        Subsignal("tdo", Pins("AA18")),
        IOStandard("LVCMOS33"),
    ),

    # Bank A (Br Wide) alternate console UART for a debug probe's UART.
    #   A10 = N2 (probe_uart_tx, FPGA -> probe RX), A11 = F3 (probe_uart_rx, probe TX -> FPGA).
    #   (Moved from A9/A10 to match the Br Wide layout order.)
    # RX pulled up so the mirrored console still works when no probe is attached.
    ("probe_serial", 0,
        Subsignal("tx", Pins("N2")),
        Subsignal("rx", Pins("F3"), Misc("PULLUP TRUE")),
        IOStandard("LVCMOS33"),
    ),

    # Br Wide mated to the Pt V2 BOTTOM-side Bank C connector (J6).
    # The Br Wide mates upside-down onto J6, so every odd/even pin pair is
    # mirrored (A3<->4, A4<->3, A5<->6, A6<->5, A9<->10, A11<->12).
    # Hardware-proven (Stage 2 v6 pin_sense + Gregory's wire check), Pt V2 Rev A:
    #   A3 TCK = AB1 (J6 pin 4), A4 TMS = AA3 (J6 pin 3),
    #   A5 TDI = AA1 (J6 pin 6), A6 TDO = Y3  (J6 pin 5).
    # TMS/TDI pulled up so a disconnected probe cannot clock spurious shifts.
    ("jtag_br_bank_c", 0,
        Subsignal("tck", Pins("AB1")),
        Subsignal("tms", Pins("AA3"), Misc("PULLUP TRUE")),
        Subsignal("tdi", Pins("AA1"), Misc("PULLUP TRUE")),
        Subsignal("tdo", Pins("Y3")),
        IOStandard("LVCMOS33"),
    ),

    # Br Wide on bottom-side Bank C (J6): alternate console UART for a probe.
    # Odd/even-mirrored, hardware-proven:
    #   A9  = D16 (J6 pin 10, probe_uart_tx, FPGA -> probe RX)
    #   A11 = E16 (J6 pin 12, probe_uart_rx, probe TX -> FPGA)
    # RX pulled up so the mirrored console still works when no probe is attached.
    ("probe_serial_br_bank_c", 0,
        Subsignal("tx", Pins("D16")),
        Subsignal("rx", Pins("E16"), Misc("PULLUP TRUE")),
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
        # SSTL135 on bank 15 needs a reference voltage; bank 15 has no external
        # VREF wired for DDR3, so use the internal 0.675 V reference.
        self.add_platform_command("set_property INTERNAL_VREF 0.675 [get_iobanks 15]")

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
