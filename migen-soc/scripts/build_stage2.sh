#!/usr/bin/env bash
# Build dynamic-mcu Stage 2 on gj-007 with LiteX and Vivado 2025.2.
# Does not program the FPGA.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

source /home/greg-jack/litex-venv/bin/activate

# The venv python symlink points at system 3.12. The editable LiteX install
# was recorded against /tmp/litex, which is gone, so use ~/litex-src.
PY=/usr/bin/python3.12
export PYTHONPATH="/home/greg-jack/litex-venv/lib/python3.12/site-packages:/home/greg-jack/litex-src/migen:/home/greg-jack/litex-src/litex:/home/greg-jack/litex-src/litex-boards:/home/greg-jack/litex-src/litedram:/home/greg-jack/litex-src/pythondata-cpu-vexriscv:/home/greg-jack/litex-src/pythondata-software-picolibc:/home/greg-jack/litex-src/pythondata-software-compiler_rt:${PYTHONPATH:-}"

export PATH="/usr/bin:/bin:/home/greg-jack/Xilinx/2025.2/Vivado/bin:/home/greg-jack/Xilinx/2025.2/Vitis/gnu/riscv/lin/bin:${PATH}"

"$PY" -c 'import migen, litex, litedram; print("migen", migen.__file__); print("litex", litex.__file__); print("litedram", litedram.__file__)'
command -v vivado
command -v riscv64-unknown-elf-gcc
vivado -version | sed -n '1p'
riscv64-unknown-elf-gcc --version | sed -n '1p'

OUT="$ROOT/build/stage2_dma_jtag"
rm -rf "$OUT"
mkdir -p "$OUT"

"$PY" "$ROOT/targets/stage2_dma_jtag.py" \
  --build \
  --output-dir "$OUT" \
  --csr-csv "$OUT/csr.csv" \
  --csr-json "$OUT/csr.json"

echo
echo "===== timing summary ====="
TIM=$(find "$OUT" -name 'alchitry_pt_v2_timing.rpt' | sed -n '1p' || true)
if [ -z "${TIM}" ]; then
  TIM=$(find "$OUT" -name '*timing_summary*.rpt' | sed -n '1p' || true)
fi
if [ -n "${TIM}" ]; then
  echo "report: $TIM"
  sed -n '/Design Timing Summary/,+8p' "$TIM" | sed -n '1,16p'
else
  find "$OUT" -name '*.rpt' | sed -n '1,20p'
fi

echo
echo "===== utilization ====="
UTIL=$(find "$OUT" -name '*utilization_placed*.rpt' | sed -n '1p' || true)
if [ -z "${UTIL}" ]; then
  UTIL=$(find "$OUT" -name '*utilization*.rpt' | sed -n '1p' || true)
fi
if [ -n "${UTIL}" ]; then
  echo "report: $UTIL"
  grep -E "Slice LUTs|Slice Registers|Block RAM Tile|DSPs" "$UTIL" | sed -n '1,20p'
fi

echo
echo "===== artifacts ====="
find "$OUT" -name '*.bit' -o -name 'csr.csv' -o -name 'csr.json' | sort
BIT=$(find "$OUT" -name '*.bit' | sed -n '1p' || true)
if [ -n "${BIT}" ]; then
  echo "bitstream: $BIT"
  strings "$BIT" | sed -n '1,8p'
fi
