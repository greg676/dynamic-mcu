#!/usr/bin/env bash
# Build the dynamic-mcu Stage 3 Pt V2 IP Integrator wrapper with Vivado 2025.2.
# Instantiates packaged greg676:user:dynamic_mcu:1.0 + AMD axi_dma + axi_gpio.
# Does not program the FPGA.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
SRC="$ROOT/targets/stage3_ptv2_ip"
OUT="$ROOT/build/stage3_ptv2_ip"

export PATH="/usr/bin:/bin:/home/greg-jack/Xilinx/2025.2/Vivado/bin:${PATH}"

mkdir -p "$OUT"
cd "$OUT"
vivado -version | sed -n '1p'
vivado -mode batch -nojournal -log "$OUT/build_stage3_ptv2.log" -source "$SRC/build_stage3_ptv2.tcl"

BIT="$(find "$OUT/project/ptv2_stage3.runs/impl_1" -maxdepth 1 -name '*.bit' | sed -n '1p')"
if [ -z "$BIT" ]; then
  echo "ERROR: no bitstream produced" >&2
  exit 1
fi
cp -f "$BIT" "$OUT/ptv2_stage3_top.bit"
echo "bitstream: $OUT/ptv2_stage3_top.bit"
ls -l --time-style=long-iso "$OUT/ptv2_stage3_top.bit"
sha256sum "$OUT/ptv2_stage3_top.bit"
