# build_stage3_ptv2.tcl - Vivado 2025.2 batch build of the Stage 3 Pt V2 wrapper.
# Instantiates the packaged greg676:user:dynamic_mcu:1.0 IP together with AMD
# axi_dma (MM2S -> S2MM DDR3 loopback through S_AXI_DDR) and axi_gpio in the
# block design mcu_bd, wraps it with ptv2_stage3_top, and builds the bitstream.
# Does not program the FPGA.
#
# Usage: vivado -mode batch -source build_stage3_ptv2.tcl
# Optional env: STAGE3_JOBS (default 8)

set script_dir [file dirname [file normalize [info script]]]
set repo_root  [file normalize [file join $script_dir .. .. ..]]
set ip_repo    [file join $repo_root ip_repo]
set ip_hdl     [file join $ip_repo dynamic_mcu_1.0 hdl]
set build_dir  [file join $repo_root migen-soc build stage3_ptv2_ip]
set proj_dir   [file join $build_dir project]
set part       xc7a100tfgg484-2
set jobs 8
if {[info exists ::env(STAGE3_JOBS)]} { set jobs $::env(STAGE3_JOBS) }

file mkdir $build_dir
create_project -force ptv2_stage3 $proj_dir -part $part
set_property target_language Verilog [current_project]
set_property ip_repo_paths [list $ip_repo] [current_project]
update_ip_catalog -rebuild

# Board wrapper + constraints (board pins live only here).
add_files -norecurse [file join $script_dir ptv2_stage3_top.v]
add_files -fileset constrs_1 -norecurse [file join $script_dir ptv2_stage3.xdc]

# BIOS ROM / SRAM / identifier memory init files used by $readmemh inside the IP.
foreach f {dynamic_mcu_core_rom.init dynamic_mcu_core_sram.init dynamic_mcu_core_mem.init} {
    add_files -norecurse [file join $ip_hdl $f]
    set_property file_type {Memory Initialization Files} [get_files [file join $ip_hdl $f]]
}
set_property include_dirs [list $ip_hdl] [get_filesets sources_1]

# ---------------------------------------------------------------------------
# Block design mcu_bd
# ---------------------------------------------------------------------------
create_bd_design mcu_bd

# External ports
create_bd_port -dir I -type clk -freq_hz 100000000 clk100
set_property CONFIG.ASSOCIATED_RESET {cpu_reset_n} [get_bd_ports clk100]
create_bd_port -dir I -type rst cpu_reset_n
set_property CONFIG.POLARITY ACTIVE_LOW [get_bd_ports cpu_reset_n]
create_bd_port -dir O uart_tx
create_bd_port -dir I uart_rx
create_bd_port -dir I jtag_tck
create_bd_port -dir I jtag_tms
create_bd_port -dir I jtag_tdi
create_bd_port -dir O jtag_tdo
create_bd_port -dir O -from 7 -to 0 leds

create_bd_port -dir O -from 13 -to 0 ddram_a
create_bd_port -dir O -from 2 -to 0 ddram_ba
create_bd_port -dir O ddram_cas_n
create_bd_port -dir O ddram_cke
create_bd_port -dir O -type clk ddram_clk_n
create_bd_port -dir O -type clk ddram_clk_p
create_bd_port -dir O ddram_cs_n
create_bd_port -dir O -from 1 -to 0 ddram_dm
create_bd_port -dir IO -from 15 -to 0 ddram_dq
create_bd_port -dir IO -from 1 -to 0 ddram_dqs_n
create_bd_port -dir IO -from 1 -to 0 ddram_dqs_p
create_bd_port -dir O ddram_odt
create_bd_port -dir O ddram_ras_n
create_bd_port -dir O ddram_reset_n
create_bd_port -dir O ddram_we_n

# dynamic_mcu (STAGE_ID = 8 -> leds[7:4] = 1000)
set mcu [create_bd_cell -type ip -vlnv greg676:user:dynamic_mcu:1.0 dynamic_mcu_0]
set_property -dict [list CONFIG.STAGE_ID {8}] $mcu

# Reset synchronizer. dynamic_mcu_0 runs its CPU/AXI logic on the raw 100 MHz
# sys_clk input (its internal PLLE2 only makes the DDR3 4x/2x clocks), so every
# AXI block shares clk100. The MCU holds itself in reset until its PLL locks;
# the synchronized peripheral_aresetn is used for the AMD AXI blocks.
set rst [create_bd_cell -type ip -vlnv xilinx.com:ip:proc_sys_reset:5.0 rst_clk100_0]

# AMD AXI DMA, simple mode, 64-bit memory ports to match S_AXI_DDR.
set dma [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_dma:7.1 axi_dma_0]
set_property -dict [list \
    CONFIG.c_include_sg {0} \
    CONFIG.c_sg_length_width {26} \
    CONFIG.c_include_mm2s {1} \
    CONFIG.c_include_s2mm {1} \
    CONFIG.c_m_axi_mm2s_data_width {64} \
    CONFIG.c_m_axi_s2mm_data_width {64} \
    CONFIG.c_m_axis_mm2s_tdata_width {64} \
    CONFIG.c_s_axis_s2mm_tdata_width {64} \
    CONFIG.c_mm2s_burst_size {64} \
    CONFIG.c_s2mm_burst_size {64} \
    CONFIG.c_include_mm2s_dre {0} \
    CONFIG.c_include_s2mm_dre {0} \
] $dma

# DDR3 -> MM2S -> stream FIFO -> S2MM -> DDR3 loopback.
set dfifo [create_bd_cell -type ip -vlnv xilinx.com:ip:axis_data_fifo:2.0 axis_data_fifo_0]
set_property -dict [list CONFIG.FIFO_DEPTH {512}] $dfifo

# Internal AXIS DMA loopback (M_AXIS -> S_AXIS of dynamic_mcu).
set ififo [create_bd_cell -type ip -vlnv xilinx.com:ip:axis_data_fifo:2.0 axis_data_fifo_1]
set_property -dict [list CONFIG.FIFO_DEPTH {16}] $ififo

# DMA memory masters -> S_AXI_DDR
set sc0 [create_bd_cell -type ip -vlnv xilinx.com:ip:smartconnect:1.0 smartconnect_0]
set_property -dict [list CONFIG.NUM_SI {2} CONFIG.NUM_MI {1}] $sc0

# MCU peripheral master -> axi_dma S_AXI_LITE + axi_gpio
set sc1 [create_bd_cell -type ip -vlnv xilinx.com:ip:smartconnect:1.0 smartconnect_1]
set_property -dict [list CONFIG.NUM_SI {1} CONFIG.NUM_MI {2}] $sc1

set gpio [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_gpio:2.0 axi_gpio_0]
set_property -dict [list CONFIG.C_GPIO_WIDTH {32} CONFIG.C_ALL_OUTPUTS {1}] $gpio

# Clock / reset
connect_bd_net [get_bd_ports clk100] [get_bd_pins dynamic_mcu_0/sys_clk] \
    [get_bd_pins rst_clk100_0/slowest_sync_clk] \
    [get_bd_pins axi_dma_0/s_axi_lite_aclk] [get_bd_pins axi_dma_0/m_axi_mm2s_aclk] [get_bd_pins axi_dma_0/m_axi_s2mm_aclk] \
    [get_bd_pins axis_data_fifo_0/s_axis_aclk] [get_bd_pins axis_data_fifo_1/s_axis_aclk] \
    [get_bd_pins smartconnect_0/aclk] [get_bd_pins smartconnect_1/aclk] \
    [get_bd_pins axi_gpio_0/s_axi_aclk]
connect_bd_net [get_bd_ports cpu_reset_n] [get_bd_pins dynamic_mcu_0/sys_rst_n] [get_bd_pins rst_clk100_0/ext_reset_in]
connect_bd_net [get_bd_pins rst_clk100_0/peripheral_aresetn] \
    [get_bd_pins axi_dma_0/axi_resetn] \
    [get_bd_pins axis_data_fifo_0/s_axis_aresetn] [get_bd_pins axis_data_fifo_1/s_axis_aresetn] \
    [get_bd_pins smartconnect_0/aresetn] [get_bd_pins smartconnect_1/aresetn] \
    [get_bd_pins axi_gpio_0/s_axi_aresetn]

# Board I/O of the MCU
foreach p {uart_tx uart_rx jtag_tck jtag_tms jtag_tdi jtag_tdo leds
           ddram_a ddram_ba ddram_cas_n ddram_cke ddram_clk_n ddram_clk_p ddram_cs_n
           ddram_dm ddram_dq ddram_dqs_n ddram_dqs_p ddram_odt ddram_ras_n ddram_reset_n ddram_we_n} {
    connect_bd_net [get_bd_ports $p] [get_bd_pins dynamic_mcu_0/$p]
}

# AXI DMA stream loopback
connect_bd_intf_net [get_bd_intf_pins axi_dma_0/M_AXIS_MM2S] [get_bd_intf_pins axis_data_fifo_0/S_AXIS]
connect_bd_intf_net [get_bd_intf_pins axis_data_fifo_0/M_AXIS] [get_bd_intf_pins axi_dma_0/S_AXIS_S2MM]

# Internal AXIS loopback
connect_bd_intf_net [get_bd_intf_pins dynamic_mcu_0/M_AXIS] [get_bd_intf_pins axis_data_fifo_1/S_AXIS]
connect_bd_intf_net [get_bd_intf_pins axis_data_fifo_1/M_AXIS] [get_bd_intf_pins dynamic_mcu_0/S_AXIS]

# DMA memory masters -> S_AXI_DDR
connect_bd_intf_net [get_bd_intf_pins axi_dma_0/M_AXI_MM2S] [get_bd_intf_pins smartconnect_0/S00_AXI]
connect_bd_intf_net [get_bd_intf_pins axi_dma_0/M_AXI_S2MM] [get_bd_intf_pins smartconnect_0/S01_AXI]
connect_bd_intf_net [get_bd_intf_pins smartconnect_0/M00_AXI] [get_bd_intf_pins dynamic_mcu_0/S_AXI_DDR]

# MCU peripheral master -> peripherals
connect_bd_intf_net [get_bd_intf_pins dynamic_mcu_0/M_AXI_DP] [get_bd_intf_pins smartconnect_1/S00_AXI]
connect_bd_intf_net [get_bd_intf_pins smartconnect_1/M00_AXI] [get_bd_intf_pins axi_dma_0/S_AXI_LITE]
connect_bd_intf_net [get_bd_intf_pins smartconnect_1/M01_AXI] [get_bd_intf_pins axi_gpio_0/S_AXI]

# External interrupts: axi_dma_0 MM2S -> ext_irq[0], S2MM -> ext_irq[1], bits [7:2] tied 0.
set irq_zero [create_bd_cell -type ip -vlnv xilinx.com:ip:xlconstant:1.1 xlconstant_irq_zero]
set_property -dict [list CONFIG.CONST_WIDTH {6} CONFIG.CONST_VAL {0}] $irq_zero
set irq_cat [create_bd_cell -type ip -vlnv xilinx.com:ip:xlconcat:2.1 xlconcat_0]
set_property -dict [list CONFIG.NUM_PORTS {3} CONFIG.IN0_WIDTH {1} CONFIG.IN1_WIDTH {1} CONFIG.IN2_WIDTH {6}] $irq_cat
connect_bd_net [get_bd_pins axi_dma_0/mm2s_introut] [get_bd_pins xlconcat_0/In0]
connect_bd_net [get_bd_pins axi_dma_0/s2mm_introut] [get_bd_pins xlconcat_0/In1]
connect_bd_net [get_bd_pins xlconstant_irq_zero/dout] [get_bd_pins xlconcat_0/In2]
connect_bd_net [get_bd_pins xlconcat_0/dout] [get_bd_pins dynamic_mcu_0/ext_irq]

# Address map
assign_bd_address
foreach sp [list [get_bd_addr_spaces axi_dma_0/Data_MM2S] [get_bd_addr_spaces axi_dma_0/Data_S2MM]] {
    foreach s [get_bd_addr_segs -of_objects $sp] {
        set_property offset 0x40000000 $s
        set_property range 256M $s
    }
}
foreach s [get_bd_addr_segs -of_objects [get_bd_addr_spaces dynamic_mcu_0/M_AXI_DP]] {
    if {[string match "*axi_dma_0*" $s]} {
        set_property offset 0x00000000 $s
        set_property range 64K $s
    } elseif {[string match "*axi_gpio_0*" $s]} {
        set_property offset 0x00010000 $s
        set_property range 64K $s
    }
}
foreach s [get_bd_addr_segs -quiet] {
    puts "STAGE3: ADDR $s offset=[get_property offset $s] range=[get_property range $s]"
}

validate_bd_design
save_bd_design

foreach p [get_bd_pins -quiet -filter {TYPE == clk}] {
    puts "STAGE3: CLKPIN $p freq=[get_property CONFIG.FREQ_HZ $p] assoc=[get_property CONFIG.ASSOCIATED_BUSIF $p]"
}

make_wrapper -files [get_files mcu_bd.bd] -top
add_files -norecurse [glob [file join $proj_dir ptv2_stage3.gen sources_1 bd mcu_bd hdl mcu_bd_wrapper.v]]
set_property top ptv2_stage3_top [current_fileset]
update_compile_order -fileset sources_1

# ---------------------------------------------------------------------------
# Synthesis, implementation, bitstream
# ---------------------------------------------------------------------------
launch_runs synth_1 -jobs $jobs
wait_on_run synth_1
puts "STAGE3: synth_1 status = [get_property STATUS [get_runs synth_1]]"
if {[get_property PROGRESS [get_runs synth_1]] ne "100%"} { error "synth_1 failed" }

launch_runs impl_1 -to_step write_bitstream -jobs $jobs
wait_on_run impl_1
puts "STAGE3: impl_1 status = [get_property STATUS [get_runs impl_1]]"
if {[get_property PROGRESS [get_runs impl_1]] ne "100%"} { error "impl_1 failed" }

open_run impl_1
report_timing_summary -file [file join $build_dir ptv2_stage3_timing.rpt]
report_utilization -file [file join $build_dir ptv2_stage3_utilization.rpt]
report_utilization -hierarchical -file [file join $build_dir ptv2_stage3_utilization_hier.rpt]
report_drc -file [file join $build_dir ptv2_stage3_drc.rpt]
report_route_status -file [file join $build_dir ptv2_stage3_route_status.rpt]
report_io -file [file join $build_dir ptv2_stage3_io.rpt]
report_clocks -file [file join $build_dir ptv2_stage3_clocks.rpt]
report_clock_interaction -file [file join $build_dir ptv2_stage3_clock_interaction.rpt]

set bit [glob -nocomplain [file join $proj_dir ptv2_stage3.runs impl_1 *.bit]]
puts "STAGE3: bitstream = $bit"
puts "STAGE3: DONE"
