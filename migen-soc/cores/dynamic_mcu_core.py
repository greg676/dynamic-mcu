#!/usr/bin/env python3
"""dynamic_mcu_core: board-agnostic, configurable Migen/LiteX VexRiscv MCU core.

Stage 3 of dynamic-mcu. This module contains NO board pins, board names or
board constraints. Every external connection is a logical port:

  sys_clk / sys_rst_n            clock + active-low reset (AXI associated clock/reset)
  ddram_*                        DDR3 device interface (7-series PHY inside the core)
  uart_tx / uart_rx              115200 console
  jtag_tck/tms/tdi/tdo           external JTAG debug (VexRiscvJTAGBridge)
  leds[7:0]                      LED ID blinks / PLL lock / DMA done / 4-bit stage ID
  s_axi_ddr_*                    AXI4 slave  -> LiteDRAM (AMD AXI DMA etc.)
  m_axi_dp_*                     AXI4-Lite master, CPU window 0x80000000 + 64 MiB
  s_axis_*                       AXI4-Stream slave  -> DDR3 (stream writer DMA)
  m_axis_*                       AXI4-Stream master <- DDR3 (stream reader DMA)
  ext_irq[7:0]                   8-bit active-high level-sensitive external IRQs

Board wrappers supply pin LOCs, IOSTANDARDs and board
clocking outside this core.
"""

import argparse
import os
import sys
from dataclasses import dataclass, fields

from migen import Signal, ClockDomain, If

from litex.gen import LiteXModule
from litex.build.generic_platform import Pins, Subsignal
from litex.build.xilinx import XilinxPlatform
from litex.soc.cores.clock import S7PLL, S7IDELAYCTRL
from litex.soc.interconnect import stream, wishbone
from litex.soc.interconnect.csr import CSRStorage, CSRStatus
from litex.soc.interconnect.csr_eventmanager import EventManager, EventSourceLevel
from litex.soc.interconnect.axi import AXILiteInterface, AXIStreamInterface, Wishbone2AXILite
from litex.soc.integration.soc import SoCCore, SoCRegion
from litex.soc.integration.builder import Builder

from litedram.modules import MT41K128M16
from litedram.phy import s7ddrphy
from litedram.frontend.axi import LiteDRAMAXIPort, LiteDRAMAXI2Native
from litedram.frontend.dma import LiteDRAMDMAReader, LiteDRAMDMAWriter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from litedram_dma import LiteDRAMCopyDMA  # noqa: E402
from vexriscv_jtag_bridge import VexRiscvJTAGBridge  # noqa: E402

M_AXI_DP_BASE = 0x80000000
M_AXI_DP_SIZE = 0x04000000
MAIN_RAM_BASE = 0x40000000
# LED ID on leds[0]: N quick blinks, then a 0.5 s off pause, repeating.
# Migen / dynamic-mcu uses N = 1 (100 ms on, 500 ms off, 600 ms period).
LED_ID_BLINKS = 1
LED_ID_ON_S = 0.100
LED_ID_GAP_S = 0.100    # off time between blinks when N > 1
LED_ID_PAUSE_S = 0.500  # off pause after the Nth blink


# Configuration ------------------------------------------------------------------------------------

@dataclass
class DynamicMCUConfig:
    cpu_variant: str = "standard+debug"
    sys_clk_freq: float = 100e6
    with_ddr3: bool = True
    with_s_axi_ddr: bool = True
    s_axi_ddr_data_width: int = 64
    s_axi_ddr_id_width: int = 4
    with_m_axi_dp: bool = True
    with_axis_dma: bool = True
    with_copy_dma: bool = True
    with_jtag: bool = True
    with_uart: bool = True
    with_gpio: bool = True
    with_ext_irq: bool = True
    num_ext_irqs: int = 8
    stage_id: int = 8
    rom_size: int = 0x10000
    sram_size: int = 0x8000
    bram_main_ram_size: int = 0x8000  # used only when with_ddr3 is False

    def check(self):
        if self.s_axi_ddr_data_width not in (64, 128):
            raise ValueError("s_axi_ddr_data_width must be 64 or 128")
        if not (0 <= self.stage_id <= 15):
            raise ValueError("stage_id must be 0..15")
        if not (1 <= self.num_ext_irqs <= 32):
            raise ValueError("num_ext_irqs must be 1..32")
        if not self.with_ddr3:
            # DRAM-backed engines need DDR3.
            self.with_s_axi_ddr = False
            self.with_axis_dma = False
            self.with_copy_dma = False
        return self


# Logical (board-agnostic) platform ----------------------------------------------------------------

def core_io(cfg):
    io = [
        ("sys_clk", 0, Pins(1)),
        ("sys_rst_n", 0, Pins(1)),
    ]
    if cfg.with_ddr3:
        io.append(("ddram", 0,
            Subsignal("a", Pins(14)),
            Subsignal("ba", Pins(3)),
            Subsignal("ras_n", Pins(1)),
            Subsignal("cas_n", Pins(1)),
            Subsignal("we_n", Pins(1)),
            Subsignal("cs_n", Pins(1)),
            Subsignal("cke", Pins(1)),
            Subsignal("odt", Pins(1)),
            Subsignal("reset_n", Pins(1)),
            Subsignal("dm", Pins(2)),
            Subsignal("dq", Pins(16)),
            Subsignal("dqs_p", Pins(2)),
            Subsignal("dqs_n", Pins(2)),
            Subsignal("clk_p", Pins(1)),
            Subsignal("clk_n", Pins(1)),
        ))
    if cfg.with_uart:
        io.append(("uart", 0, Subsignal("tx", Pins(1)), Subsignal("rx", Pins(1))))
    if cfg.with_jtag:
        io.append(("jtag", 0,
            Subsignal("tck", Pins(1)),
            Subsignal("tms", Pins(1)),
            Subsignal("tdi", Pins(1)),
            Subsignal("tdo", Pins(1)),
        ))
    if cfg.with_gpio:
        io.append(("leds", 0, Pins(8)))
    if cfg.with_ext_irq:
        io.append(("ext_irq", 0, Pins(cfg.num_ext_irqs)))
    return io


class CorePlatform(XilinxPlatform):
    def __init__(self, cfg, name="dynamic_mcu_core"):
        # Device only selects 7-series primitive overrides; no pins or constraints.
        XilinxPlatform.__init__(self, "xc7a100t", core_io(cfg), toolchain="vivado", name=name)


# Clocking -----------------------------------------------------------------------------------------

class CoreCRG(LiteXModule):
    """sys = sys_clk. With DDR3, an internal PLL derives sys4x, sys4x_dqs (90 deg), idelay 200 MHz."""

    def __init__(self, platform, sys_clk_freq, with_ddr3):
        self.cd_sys = ClockDomain()
        clk = platform.request("sys_clk")
        rst_n = platform.request("sys_rst_n")
        self.comb += self.cd_sys.clk.eq(clk)
        self.locked = Signal(reset=1)
        if with_ddr3:
            self.cd_sys4x = ClockDomain()
            self.cd_sys4x_dqs = ClockDomain()
            self.cd_idelay = ClockDomain()
            self.pll = pll = S7PLL(speedgrade=-2)
            self.comb += pll.reset.eq(~rst_n)
            pll.register_clkin(clk, sys_clk_freq)
            pll.create_clkout(self.cd_sys4x, 4 * sys_clk_freq)
            pll.create_clkout(self.cd_sys4x_dqs, 4 * sys_clk_freq, phase=90)
            pll.create_clkout(self.cd_idelay, 200e6)
            self.comb += self.locked.eq(pll.locked)
            self.idelayctrl = S7IDELAYCTRL(self.cd_idelay)
        self.comb += self.cd_sys.rst.eq(~rst_n | ~self.locked)


# Status LEDs --------------------------------------------------------------------------------------

class LedIdBlink(LiteXModule):
    """LED ID pattern: n quick blinks (on_s on, gap_s off between blinks),
    then pause_s off, repeating. Starts with the first blink on."""

    def __init__(self, pad, sys_clk_freq, n=LED_ID_BLINKS,
                 on_s=LED_ID_ON_S, gap_s=LED_ID_GAP_S, pause_s=LED_ID_PAUSE_S):
        if n < 1:
            raise ValueError("LED ID blink count must be >= 1")
        on_cycles = max(1, int(round(sys_clk_freq * on_s)))
        gap_cycles = max(1, int(round(sys_clk_freq * gap_s)))
        pause_cycles = max(1, int(round(sys_clk_freq * pause_s)))
        timer = Signal(max=max(on_cycles, gap_cycles, pause_cycles))
        blinks = Signal(max=n + 1)
        led = Signal()
        self.comb += pad.eq(led)

        def phase(cycles, *next_state):
            return If(timer == cycles - 1, timer.eq(0), *next_state).Else(timer.eq(timer + 1))

        ST_ON, ST_GAP, ST_PAUSE = 0, 1, 2
        state = Signal(2, reset=ST_ON)
        self.comb += led.eq(state == ST_ON)
        self.sync += [
            If(state == ST_ON,
                phase(on_cycles,
                    If(blinks == n - 1, state.eq(ST_PAUSE)).Else(state.eq(ST_GAP))),
            ).Elif(state == ST_GAP,
                phase(gap_cycles, blinks.eq(blinks + 1), state.eq(ST_ON)),
            ).Else(
                phase(pause_cycles, blinks.eq(0), state.eq(ST_ON)),
            )
        ]


class StatusLEDs(LiteXModule):
    """leds[0] LED ID (N quick blinks + 0.5 s off; N = 1 for dynamic-mcu),
    leds[1] PLL lock, leds[2] DMA done, leds[3] spare,
    leds[7:4] stage ID (leds[4] = LSB). CSR out overrides leds[7:4]."""

    def __init__(self, pads, sys_clk_freq, stage_id, locked, dma_done):
        self.out = CSRStorage(4, reset=stage_id, name="out",
            description="Stage ID on leds[7:4] (bit 0 = leds[4]).")
        self.led_id = LedIdBlink(pads[0], sys_clk_freq)
        self.comb += [
            pads[1].eq(locked),
            pads[2].eq(dma_done),
            pads[3].eq(0),
            pads[4:8].eq(self.out.storage),
        ]


# Copy DMA + cycle counter -------------------------------------------------------------------------

class CopyDMAWithCycles(LiteXModule):
    """LiteDRAMCopyDMA plus a 32-bit hardware cycle counter.

    cycles counts sys_clk cycles from the moment both reader and writer are
    enabled until the writer reports done; it holds the last transfer duration.
    """

    def __init__(self, sdram):
        self.submodules.engine = engine = LiteDRAMCopyDMA(sdram)
        # (no reader/writer aliases: LiteX would collect their CSRs twice)
        self.done = engine.writer._done.status
        self.cycles = CSRStatus(32, description="sys_clk cycles of the last copy DMA transfer.")
        running = Signal()
        active = Signal()
        self.comb += active.eq(engine.reader._enable.storage & engine.writer._enable.storage)
        self.sync += [
            If(~active,
                running.eq(0),
            ).Elif(~running & ~engine.writer._done.status,
                running.eq(1),
                self.cycles.status.eq(0),
            ).Elif(running & ~engine.writer._done.status,
                self.cycles.status.eq(self.cycles.status + 1),
            ).Elif(running & engine.writer._done.status,
                running.eq(0),
            ),
        ]


# AXI4-Stream <-> DDR3 DMA -------------------------------------------------------------------------

class StreamDMA(LiteXModule):
    """Single-channel 32-bit S_AXIS (stream -> DDR3) and M_AXIS (DDR3 -> stream).

    Writer: S_AXIS beats are width-converted to DRAM words and written from
            axis_writer_base for axis_writer_length bytes (enable/done CSRs).
    Reader: DRAM words from axis_reader_base for axis_reader_length bytes are
            width-converted to 32-bit beats on M_AXIS; tlast on the final beat.
    Addresses are byte offsets from the start of DDR3. Lengths must be
    multiples of the DRAM word (16 bytes).
    """

    def __init__(self, sdram, s_axis, m_axis):
        wr_port = sdram.crossbar.get_port(mode="write")
        rd_port = sdram.crossbar.get_port(mode="read")
        dw = wr_port.data_width

        # Stream -> DDR3
        self.writer = writer = LiteDRAMDMAWriter(wr_port, fifo_depth=32, with_csr=True)
        self.up = up = stream.Converter(32, dw)
        self.comb += [
            up.sink.valid.eq(s_axis.valid),
            up.sink.data.eq(s_axis.data),
            s_axis.ready.eq(up.sink.ready),
            up.source.connect(writer.sink, omit={"last"}),
        ]

        # DDR3 -> Stream
        self.reader = reader = LiteDRAMDMAReader(rd_port, fifo_depth=32, with_csr=True)
        self.down = down = stream.Converter(dw, 32)
        self.comb += [
            reader.source.connect(down.sink, omit={"last"}),
            down.sink.last.eq(reader.source.last),
            m_axis.valid.eq(down.source.valid),
            m_axis.data.eq(down.source.data),
            m_axis.keep.eq(0xF),
            m_axis.last.eq(down.source.last),
            down.source.ready.eq(m_axis.ready),
        ]


# External Interrupts ------------------------------------------------------------------------------

class ExternalIRQ(LiteXModule):
    """Active-high level-sensitive external interrupt aggregator (ext_irq[N-1:0]).

    Exposes standard LiteX EventManager CSRs (ev_status, ev_pending, ev_enable)
    where bit i maps to ext_irq[i], wired to a single VexRiscv IRQ line.
    """

    def __init__(self, pads):
        self.ev = EventManager()
        for i in range(len(pads)):
            src = EventSourceLevel(
                name=f"ext{i}",
                description=f"External active-high level interrupt {i}.",
            )
            setattr(self.ev, f"ext{i}", src)
            self.comb += src.trigger.eq(pads[i])
        self.ev.finalize()


# Core ---------------------------------------------------------------------------------------------

class DynamicMCUCore(SoCCore):
    def __init__(self, cfg=None, platform=None, **kwargs):
        cfg = (cfg or DynamicMCUConfig()).check()
        self.cfg = cfg
        platform = platform or CorePlatform(cfg)
        self.crg = CoreCRG(platform, cfg.sys_clk_freq, cfg.with_ddr3)

        kwargs.setdefault("cpu_type", "vexriscv")
        kwargs["cpu_variant"] = cfg.cpu_variant
        kwargs["integrated_rom_size"] = cfg.rom_size
        kwargs["integrated_sram_size"] = cfg.sram_size
        kwargs["integrated_main_ram_size"] = 0 if cfg.with_ddr3 else cfg.bram_main_ram_size
        kwargs["with_uart"] = False
        SoCCore.__init__(self, platform, cfg.sys_clk_freq,
            ident="dynamic-mcu core stage {}".format(cfg.stage_id), **kwargs)

        if cfg.with_uart:
            self.add_uart(name="uart", uart_name="uart", baudrate=115200)

        if cfg.with_ddr3:
            self.ddrphy = s7ddrphy.A7DDRPHY(
                platform.request("ddram"),
                memtype="DDR3",
                nphases=4,
                sys_clk_freq=cfg.sys_clk_freq,
                iodelay_clk_freq=200e6,
            )
            self.add_sdram("sdram", phy=self.ddrphy,
                module=MT41K128M16(cfg.sys_clk_freq, "1:4"), l2_cache_size=8192)

        # S_AXI_DDR: AXI4 slave directly on the LiteDRAM crossbar.
        if cfg.with_s_axi_ddr:
            self.s_axi_ddr = axi = LiteDRAMAXIPort(
                data_width=cfg.s_axi_ddr_data_width,
                address_width=32,
                id_width=cfg.s_axi_ddr_id_width,
            )
            port = self.sdram.crossbar.get_port(data_width=cfg.s_axi_ddr_data_width)
            self.s_axi_ddr_conv = LiteDRAMAXI2Native(axi, port, base_address=MAIN_RAM_BASE)
            self._connect_pads(axi, "s_axi_ddr", mode="slave")

        # M_AXI_DP: AXI4-Lite master for the external peripheral window.
        if cfg.with_m_axi_dp:
            self.m_axi_dp = axil = AXILiteInterface(data_width=32, address_width=32)
            wb = wishbone.Interface(data_width=32)
            self.bus.add_slave("m_axi_dp", slave=wb,
                region=SoCRegion(origin=M_AXI_DP_BASE, size=M_AXI_DP_SIZE, cached=False))
            self.m_axi_dp_bridge = Wishbone2AXILite(wb, axil, base_address=M_AXI_DP_BASE)
            self._connect_pads(axil, "m_axi_dp", mode="master")

        # AXI4-Stream DMA.
        if cfg.with_axis_dma:
            self.s_axis = s_axis = AXIStreamInterface(data_width=32)
            self.m_axis = m_axis = AXIStreamInterface(data_width=32)
            self.axis_dma = StreamDMA(self.sdram, s_axis, m_axis)
            self._connect_pads(s_axis, "s_axis", mode="slave")
            self._connect_pads(m_axis, "m_axis", mode="master")

        # Copy DMA with cycle counter.
        dma_done = 0
        if cfg.with_copy_dma:
            self.dma = CopyDMAWithCycles(self.sdram)
            dma_done = self.dma.done

        if cfg.with_jtag:
            self.jtag_bridge = VexRiscvJTAGBridge(platform.request("jtag"))
            self.bus.add_master(name="jtag_debug", master=self.jtag_bridge.bus)

        if cfg.with_gpio:
            self.leds = StatusLEDs(platform.request("leds"), cfg.sys_clk_freq,
                cfg.stage_id, self.crg.locked, dma_done)

        if cfg.with_ext_irq:
            self.ext_irq = ExternalIRQ(platform.request("ext_irq"))
            self.irq.add("ext_irq")

    def _connect_pads(self, bus, name, mode):
        self.platform.add_extension(bus.get_ios(name))
        pads = self.platform.request(name)
        self.comb += bus.connect_to_pads(pads, mode=mode)


def build_core(cfg, output_dir, build_name="dynamic_mcu_core"):
    cfg.check()
    platform = CorePlatform(cfg, name=build_name)
    soc = DynamicMCUCore(cfg, platform=platform)
    builder = Builder(soc, output_dir=output_dir,
        csr_csv=os.path.join(output_dir, "csr.csv"),
        csr_json=os.path.join(output_dir, "csr.json"))
    builder.build(run=False, build_name=build_name)
    return soc, builder


def _str2bool(v):
    if isinstance(v, bool):
        return v
    return str(v).lower() in ("1", "true", "yes", "on")


def add_config_args(parser):
    d = DynamicMCUConfig()
    parser.add_argument("--cpu-variant", default=d.cpu_variant)
    parser.add_argument("--sys-clk-freq", type=float, default=d.sys_clk_freq)
    for f in fields(DynamicMCUConfig):
        if f.name.startswith("with_"):
            parser.add_argument("--" + f.name.replace("_", "-"), type=_str2bool,
                default=getattr(d, f.name), metavar="BOOL")
    parser.add_argument("--s-axi-ddr-data-width", type=int, default=d.s_axi_ddr_data_width, choices=[64, 128])
    parser.add_argument("--s-axi-ddr-id-width", type=int, default=d.s_axi_ddr_id_width)
    parser.add_argument("--stage-id", type=int, default=d.stage_id)


def config_from_args(args):
    cfg = DynamicMCUConfig()
    for f in fields(cfg):
        if hasattr(args, f.name):
            setattr(cfg, f.name, getattr(args, f.name))
    return cfg.check()


def main():
    parser = argparse.ArgumentParser(description="Generate the board-agnostic dynamic_mcu core (Verilog only).")
    add_config_args(parser)
    parser.add_argument("--output-dir", default=os.path.join(HERE, "..", "build", "stage3_core"))
    args = parser.parse_args()
    cfg = config_from_args(args)
    build_core(cfg, os.path.abspath(args.output_dir))
    print("Generated", os.path.abspath(args.output_dir))


if __name__ == "__main__":
    main()
