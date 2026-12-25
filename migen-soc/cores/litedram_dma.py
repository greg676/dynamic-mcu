#!/usr/bin/env python3
"""Reusable DDR3-to-DDR3 copy DMA for LiteDRAM.

reader (LiteDRAMDMAReader, CSR controlled) -> SyncFIFO -> writer
(LiteDRAMDMAWriter, CSR controlled), each on its own LiteDRAM crossbar port.

Addresses programmed into the CSRs are byte offsets from the start of the
DRAM (MAIN_RAM base 0x40000000 is offset 0). Lengths are in bytes and must be
multiples of the DRAM word (16 bytes for the Pt V2 x16 DDR3 at 1:4).

Typical use from the BIOS:
  dma_reader_base / dma_reader_length
  dma_writer_base / dma_writer_length   (same length)
  enable writer first, then reader
  poll dma_writer_done
"""

from litex.gen import LiteXModule
from litex.soc.interconnect import stream

from litedram.frontend.dma import LiteDRAMDMAReader, LiteDRAMDMAWriter


class LiteDRAMCopyDMA(LiteXModule):
    def __init__(self, sdram, fifo_depth=64):
        rd_port = sdram.crossbar.get_port(mode="read")
        wr_port = sdram.crossbar.get_port(mode="write")
        self.word_bytes = rd_port.data_width // 8

        self.reader = LiteDRAMDMAReader(rd_port, fifo_depth=fifo_depth, with_csr=True)
        self.writer = LiteDRAMDMAWriter(wr_port, fifo_depth=fifo_depth, with_csr=True)
        self.fifo = stream.SyncFIFO([("data", rd_port.data_width)], fifo_depth, buffered=True)

        self.comb += [
            self.reader.source.connect(self.fifo.sink),
            self.fifo.source.connect(self.writer.sink),
        ]
