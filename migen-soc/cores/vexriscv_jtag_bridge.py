#!/usr/bin/env python3
"""Reusable VexRiscv debug support: external-JTAG to Wishbone bridge.

Why this exists
---------------
The LiteX VexRiscv debug variants (standard+debug -> VexRiscv_Debug) do not
expose JTAG pins, and the LiteX CPU wrapper has no add_jtag(). Their
DebugPlugin is reached through a memory-mapped Wishbone slave that LiteX maps
at vexriscv_debug (0xf00f0000). SpinalHDL's JtagBridge + SystemDebugger turn an
external JTAG TAP into a memory-bus master, and OpenOCD's vexriscv target
(SpinalHDL openocd_riscv) speaks exactly that protocol. This module
re-implements that bridge in Migen so a CMSIS-DAP probe on external JTAG pins
can halt, inspect and load the CPU.

Protocol (matches SpinalHDL JtagBridge, IR length 4):
  IR 1  IDCODE  DR 32 bits, 0x10001FFF
  IR 2  CMD     DR bit stream, LSB first:
                  [7:0]   header (0 = memory command)
                  [39:8]  address (byte address)
                  [71:40] data
                  [72]    write (1 = write, 0 = read)
                  [74:73] size (0 = byte, 1 = half, 2 = word)
  IR 3  RSP     DR: bit0 valid, bit1 error, bits[33:2] data.
                Read data is shifted right so the addressed byte/half lane is
                in the low bits, as SpinalHDL's bus adapters do.

Clocking
--------
TCK is NOT used as a clock. TCK/TMS/TDI are synchronized into the sys clock
domain and TCK edges are detected there, so the TCK pin does not need to be
clock-capable and no CLOCK_DEDICATED_ROUTE constraint is needed. Keep TCK
well below sys_clk/8 (CMSIS-DAP is typically <= 10 MHz).

Board-agnostic: pads needs tck, tms, tdi, tdo.
"""

from migen import Signal, Cat, If, Case, Mux
from migen.genlib.cdc import MultiReg

from litex.gen import LiteXModule
from litex.soc.interconnect import wishbone

JTAG_IDCODE = 0x10001FFF

(TLR, RTI,
 SEL_DR, CAP_DR, SH_DR, EX1_DR, PA_DR, EX2_DR, UP_DR,
 SEL_IR, CAP_IR, SH_IR, EX1_IR, PA_IR, EX2_IR, UP_IR) = range(16)

IR_IDCODE = 1
IR_CMD    = 2
IR_RSP    = 3
IR_BYPASS = 0xF


class VexRiscvJTAGBridge(LiteXModule):
    def __init__(self, pads, idcode=JTAG_IDCODE):
        self.bus = bus = wishbone.Interface(data_width=32, address_width=32, addressing="word")

        # Synchronize JTAG inputs into sys. ---------------------------------------------
        tck_s = Signal()
        tms_s = Signal(reset=1)
        tdi_s = Signal()
        tck_d = Signal()
        self.specials += [
            MultiReg(pads.tck, tck_s),
            MultiReg(pads.tms, tms_s),
            MultiReg(pads.tdi, tdi_s),
        ]
        self.sync += tck_d.eq(tck_s)
        rise = Signal()
        fall = Signal()
        self.comb += [
            rise.eq( tck_s & ~tck_d),
            fall.eq(~tck_s &  tck_d),
        ]

        # TAP FSM -----------------------------------------------------------------------
        state = Signal(4, reset=TLR)
        tms = tms_s
        nxt = Signal(4)
        self.comb += Case(state, {
            TLR:    nxt.eq(Mux(tms, TLR, RTI)),
            RTI:    nxt.eq(Mux(tms, SEL_DR, RTI)),
            SEL_DR: nxt.eq(Mux(tms, SEL_IR, CAP_DR)),
            CAP_DR: nxt.eq(Mux(tms, EX1_DR, SH_DR)),
            SH_DR:  nxt.eq(Mux(tms, EX1_DR, SH_DR)),
            EX1_DR: nxt.eq(Mux(tms, UP_DR, PA_DR)),
            PA_DR:  nxt.eq(Mux(tms, EX2_DR, PA_DR)),
            EX2_DR: nxt.eq(Mux(tms, UP_DR, SH_DR)),
            UP_DR:  nxt.eq(Mux(tms, SEL_DR, RTI)),
            SEL_IR: nxt.eq(Mux(tms, TLR, CAP_IR)),
            CAP_IR: nxt.eq(Mux(tms, EX1_IR, SH_IR)),
            SH_IR:  nxt.eq(Mux(tms, EX1_IR, SH_IR)),
            EX1_IR: nxt.eq(Mux(tms, UP_IR, PA_IR)),
            PA_IR:  nxt.eq(Mux(tms, EX2_IR, PA_IR)),
            EX2_IR: nxt.eq(Mux(tms, UP_IR, SH_IR)),
            UP_IR:  nxt.eq(Mux(tms, SEL_DR, RTI)),
        })

        ir       = Signal(4, reset=IR_IDCODE)
        ir_shift = Signal(4)
        bypass   = Signal()
        dr_id    = Signal(32)
        dr_rsp   = Signal(34)

        cmd_bit_valid = Signal()
        cmd_bit_data  = Signal()
        cmd_bit_last  = Signal()
        rsp_capture   = Signal()

        self.sync += [
            cmd_bit_valid.eq(0),
            rsp_capture.eq(0),
            If(rise,
                state.eq(nxt),
                bypass.eq(tdi_s),
                # Instruction register.
                If(state == TLR,    ir.eq(IR_IDCODE)),
                If(state == CAP_IR, ir_shift.eq(0b0001)),
                If(state == SH_IR,  ir_shift.eq(Cat(ir_shift[1:4], tdi_s))),
                If(state == UP_IR,  ir.eq(ir_shift)),
                # IDCODE data register.
                If((state == CAP_DR) & (ir == IR_IDCODE), dr_id.eq(idcode)),
                If((state == SH_DR)  & (ir == IR_IDCODE), dr_id.eq(Cat(dr_id[1:32], tdi_s))),
                # Response data register (loaded from rsp_* below on capture).
                If((state == CAP_DR) & (ir == IR_RSP), rsp_capture.eq(1)),
                If((state == SH_DR)  & (ir == IR_RSP), dr_rsp.eq(Cat(dr_rsp[1:34], tdi_s))),
                # Command data register: each shift edge (incl. the exit edge) carries one bit.
                If((state == SH_DR) & (ir == IR_CMD),
                    cmd_bit_valid.eq(1),
                    cmd_bit_data.eq(tdi_s),
                    cmd_bit_last.eq(tms),   # TMS=1 on a shift edge exits Shift-DR.
                ),
            ),
        ]

        # TDO: combinational select, registered on the falling edge of TCK.
        tdo_comb = Signal()
        self.comb += [
            tdo_comb.eq(bypass),
            If(state == SH_IR, tdo_comb.eq(ir_shift[0])),
            If(state == SH_DR,
                If(ir == IR_IDCODE, tdo_comb.eq(dr_id[0]))
                .Elif(ir == IR_RSP, tdo_comb.eq(dr_rsp[0]))
                .Else(tdo_comb.eq(bypass))
            ),
        ]
        tdo_reg = Signal()
        self.sync += If(fall, tdo_reg.eq(tdo_comb))
        self.comb += pads.tdo.eq(tdo_reg)

        # Command assembler -------------------------------------------------------------
        # New bits enter at bit 74 and shift down, so after 75 bits bit 0 is the first bit.
        shreg   = Signal(75)
        count   = Signal(8)
        shifted = Signal(75)
        self.comb += shifted.eq(Cat(shreg[1:75], cmd_bit_data))

        mem_start = Signal()
        mem_addr  = Signal(32)
        mem_data  = Signal(32)
        mem_wr    = Signal()
        mem_size  = Signal(2)

        self.sync += [
            mem_start.eq(0),
            If(cmd_bit_valid,
                shreg.eq(shifted),
                If(cmd_bit_last,
                    count.eq(0),
                    If((count == 74) & (shifted[0:8] == 0),
                        mem_start.eq(1),
                        mem_addr.eq(shifted[8:40]),
                        mem_data.eq(shifted[40:72]),
                        mem_wr.eq(shifted[72]),
                        mem_size.eq(shifted[73:75]),
                    ),
                ).Elif(count != 255,
                    count.eq(count + 1),
                ),
            ),
        ]

        # Response ----------------------------------------------------------------------
        rsp_valid = Signal()
        rsp_error = Signal()
        rsp_data  = Signal(32)
        self.sync += [
            If(cmd_bit_valid, rsp_valid.eq(0)),
            If(rsp_capture,   dr_rsp.eq(Cat(rsp_valid, rsp_error, rsp_data))),
        ]

        # Wishbone master ---------------------------------------------------------------
        addr_lo = mem_addr[0:2]
        sel     = Signal(4)
        wdata   = Signal(32)
        self.comb += Case(mem_size, {
            0: [
                sel.eq(Mux(addr_lo[1],
                           Mux(addr_lo[0], 0b1000, 0b0100),
                           Mux(addr_lo[0], 0b0010, 0b0001))),
                wdata.eq(Cat(mem_data[0:8], mem_data[0:8], mem_data[0:8], mem_data[0:8])),
            ],
            1: [
                sel.eq(Mux(addr_lo[1], 0b1100, 0b0011)),
                wdata.eq(Cat(mem_data[0:16], mem_data[0:16])),
            ],
            "default": [
                sel.eq(0b1111),
                wdata.eq(mem_data),
            ],
        })

        busy = Signal()
        rd_lane = Signal(2)
        self.sync += [
            If(mem_start & ~busy,
                busy.eq(1),
                rd_lane.eq(addr_lo),
                bus.cyc.eq(1),
                bus.stb.eq(1),
                bus.we.eq(mem_wr),
                bus.adr.eq(mem_addr[2:]),
                bus.dat_w.eq(wdata),
                bus.sel.eq(sel),
            ),
            If(busy & (bus.ack | bus.err),
                busy.eq(0),
                bus.cyc.eq(0),
                bus.stb.eq(0),
                bus.we.eq(0),
                rsp_valid.eq(1),
                rsp_error.eq(bus.err),
                rsp_data.eq(bus.dat_r >> (rd_lane * 8)),
            ),
        ]
