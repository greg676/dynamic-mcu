# Package dynamic_mcu as a Vivado IP. Args: <ip_dir> <part>
set ip_dir [lindex $argv 0]
set part   [lindex $argv 1]
set hdl    [file join $ip_dir hdl]

create_project -force pkg_dynamic_mcu [file join $ip_dir .pkg_project] -part $part
add_files -norecurse [list \
    [file join $hdl dynamic_mcu.v] \
    [file join $hdl dynamic_mcu_core.v] \
    [file join $hdl VexRiscv_Debug.v]]
foreach f [glob -nocomplain [file join $hdl *.init]] {
    add_files -norecurse $f
    set_property file_type {Memory Initialization Files} [get_files $f]
}
set_property top dynamic_mcu [current_fileset]
update_compile_order -fileset sources_1

ipx::package_project -root_dir $ip_dir -vendor greg676 -library user -taxonomy /UserIP -import_files -force
set core [ipx::current_core]
set_property name dynamic_mcu $core
set_property version 1.0 $core
set_property display_name {dynamic-mcu VexRiscv MCU} $core
set_property description {Board-agnostic Migen/LiteX VexRiscv MCU core with LiteDRAM DDR3, optional AXI4 slave to DDR3 (S_AXI_DDR), AXI4-Lite peripheral master (M_AXI_DP), AXI4-Stream DMA, copy DMA with cycle counter, JTAG debug, UART and 8-bit external interrupt bus (ext_irq).} $core
set_property vendor_display_name {greg676} $core
set_property company_url {https://github.com/greg676/dynamic-mcu} $core

ipx::merge_project_changes files $core
foreach fg [ipx::get_file_groups -of_objects $core] {
    puts "FILEGROUP: [get_property name $fg]"
    foreach f [ipx::get_files -of_objects $fg] { puts "   [get_property name $f] type=[get_property type $f]" }
}

# Bus interfaces ---------------------------------------------------------------------------
ipx::infer_bus_interface sys_clk xilinx.com:signal:clock_rtl:1.0 $core
ipx::infer_bus_interface sys_rst_n xilinx.com:signal:reset_rtl:1.0 $core
foreach b {s_axi_ddr m_axi_dp} {
#    ipx::infer_bus_interface [get_ports -regexp ".*${b}_.*"] xilinx.com:interface:aximm_rtl:1.0 $core
}
foreach b {s_axis m_axis} {
#    ipx::infer_bus_interface [get_ports -regexp ".*${b}_.*"] xilinx.com:interface:axis_rtl:1.0 $core
}
puts "INFERRED: [ipx::get_bus_interfaces -of_objects $core]"

proc bif {names} {
    foreach n $names {
        set b [ipx::get_bus_interfaces -quiet $n -of_objects [ipx::current_core]]
        if {$b ne ""} { return $b }
    }
    return ""
}

set clk [bif {sys_clk CLK}]
set_property interface_mode slave $clk
set rst [bif {sys_rst_n RST}]
set_property interface_mode slave $rst
if {[ipx::get_bus_parameters -quiet POLARITY -of_objects $rst] eq ""} { ipx::add_bus_parameter POLARITY $rst }
set_property value ACTIVE_LOW [ipx::get_bus_parameters POLARITY -of_objects $rst]

set assoc_buses {}
foreach {name mode proto} {S_AXI_DDR slave AXI4 M_AXI_DP master AXI4LITE} {
    set b [bif [list $name [string tolower $name]]]
    if {$b eq ""} { puts "WARN: $name not present"; continue }
    set_property name $name $b
    set_property interface_mode $mode $b
    if {[ipx::get_bus_parameters -quiet PROTOCOL -of_objects $b] eq ""} { ipx::add_bus_parameter PROTOCOL $b }
    set_property value $proto [ipx::get_bus_parameters PROTOCOL -of_objects $b]
    lappend assoc_buses $name
}
foreach {name mode} {S_AXIS slave M_AXIS master} {
    set b [bif [list $name [string tolower $name]]]
    if {$b eq ""} { puts "WARN: $name not present"; continue }
    set_property name $name $b
    set_property interface_mode $mode $b
    lappend assoc_buses $name
}
if {[ipx::get_bus_parameters -quiet ASSOCIATED_BUSIF -of_objects $clk] eq ""} { ipx::add_bus_parameter ASSOCIATED_BUSIF $clk }
set_property value [join $assoc_buses ":"] [ipx::get_bus_parameters ASSOCIATED_BUSIF -of_objects $clk]
if {[ipx::get_bus_parameters -quiet ASSOCIATED_RESET -of_objects $clk] eq ""} { ipx::add_bus_parameter ASSOCIATED_RESET $clk }
set_property value sys_rst_n [ipx::get_bus_parameters ASSOCIATED_RESET -of_objects $clk]
if {[ipx::get_bus_parameters -quiet FREQ_HZ -of_objects $clk] eq ""} { ipx::add_bus_parameter FREQ_HZ $clk }
set_property value 100000000 [ipx::get_bus_parameters FREQ_HZ -of_objects $clk]

# Address space for M_AXI_DP master (64 MiB peripheral window)
set mdp [ipx::get_bus_interfaces -quiet M_AXI_DP -of_objects $core]
if {$mdp ne ""} {
    set auto [ipx::get_address_spaces -quiet m_axi_dp -of_objects $core]
    if {$auto ne ""} { set_property name M_AXI_DP $auto }
    if {[ipx::get_address_spaces -quiet M_AXI_DP -of_objects $core] eq ""} {
        ipx::add_address_space M_AXI_DP $core
    }
    set as [ipx::get_address_spaces M_AXI_DP -of_objects $core]
    set_property master_address_space_ref M_AXI_DP $mdp
    set_property range 64M $as
    set_property width 32 $as
}
set sddr [ipx::get_bus_interfaces -quiet S_AXI_DDR -of_objects $core]
if {$sddr ne ""} {
    set auto [ipx::get_memory_maps -quiet s_axi_ddr -of_objects $core]
    if {$auto ne ""} { set_property name S_AXI_DDR $auto }
    if {[ipx::get_memory_maps -quiet S_AXI_DDR -of_objects $core] eq ""} {
        ipx::add_memory_map S_AXI_DDR $core
    }
    set mm [ipx::get_memory_maps S_AXI_DDR -of_objects $core]
    set_property slave_memory_map_ref S_AXI_DDR $sddr
    set old [ipx::get_address_blocks -quiet reg0 -of_objects $mm]
    if {$old ne ""} { ipx::remove_address_block reg0 $mm }
    if {[ipx::get_address_blocks -quiet DDR3 -of_objects $mm] eq ""} {
        ipx::add_address_block DDR3 $mm
    }
    set ab [ipx::get_address_blocks DDR3 -of_objects $mm]
    set_property base_address 0x40000000 $ab
    set_property range 256M $ab
    set_property width 64 $ab
    set_property usage memory $ab
}

# ddram_clk_p/n are DDR3 device clock outputs, not IP clocks: drop auto-inferred clock interfaces
foreach n {ddram_clk_p ddram_clk_n} {
    set b [ipx::get_bus_interfaces -quiet $n -of_objects $core]
    if {$b ne ""} { ipx::remove_bus_interface $n $core }
}

# External interrupt bus (8-bit active-high level-sensitive)
if {[ipx::get_ports -quiet ext_irq -of_objects $core] ne ""} {
    ipx::infer_bus_interface ext_irq xilinx.com:signal:interrupt_rtl:1.0 $core
    set irq_b [ipx::get_bus_interfaces -quiet ext_irq -of_objects $core]
    if {$irq_b ne ""} {
        set_property interface_mode slave $irq_b
        if {[ipx::get_bus_parameters -quiet SENSITIVITY -of_objects $irq_b] eq ""} {
            ipx::add_bus_parameter SENSITIVITY $irq_b
        }
        set_property value LEVEL_HIGH [ipx::get_bus_parameters SENSITIVITY -of_objects $irq_b]
        if {[ipx::get_bus_parameters -quiet PortWidth -of_objects $irq_b] eq ""} {
            ipx::add_bus_parameter PortWidth $irq_b
        }
        set_property value 8 [ipx::get_bus_parameters PortWidth -of_objects $irq_b]
    }
}

# Parameters -------------------------------------------------------------------------------
# ENABLE_* stay integer (0/1) parameters.
array set enable_of {
    S_AXI_DDR ENABLE_S_AXI_DDR
    M_AXI_DP  ENABLE_M_AXI_DP
    S_AXIS    ENABLE_AXIS_DMA
    M_AXIS    ENABLE_AXIS_DMA
    ext_irq   ENABLE_EXT_IRQ
}
foreach name [array names enable_of] {
    set b [ipx::get_bus_interfaces -quiet $name -of_objects $core]
    if {$b ne ""} {
        set_property enablement_dependency "\$$enable_of($name) = 1" $b
    }
}
foreach {prefix param} {s_axi_ddr_ ENABLE_S_AXI_DDR m_axi_dp_ ENABLE_M_AXI_DP s_axis_ ENABLE_AXIS_DMA m_axis_ ENABLE_AXIS_DMA ddram_ ENABLE_DDR3 jtag_ ENABLE_JTAG uart_ ENABLE_UART leds ENABLE_GPIO ext_irq ENABLE_EXT_IRQ} {
    foreach pp [ipx::get_ports -quiet "$prefix*" -of_objects $core] {
        set_property enablement_dependency "\$$param = 1" $pp
    }
}

puts "USER PARAMS: [ipx::get_user_parameters -of_objects $core]"
puts "HDL PARAMS: [ipx::get_hdl_parameters -of_objects $core]"
# Tie-off values for optional input ports (used when the interface is disabled/unconnected)
foreach pp [ipx::get_ports -of_objects $core] {
    set dep [get_property enablement_dependency $pp]
    if {$dep ne "" && [get_property direction $pp] eq "in"} {
        set nm [get_property name $pp]
        if {$nm in {uart_rx jtag_tms jtag_tdi}} { set_property driver_value 1 $pp } else { set_property driver_value 0 $pp }
    }
}

ipx::create_xgui_files $core
# Organized configuration wizard pages (keep generated update/validate procs)
set xgui_file [file join $ip_dir xgui dynamic_mcu_v1_0.tcl]
set fh [open $xgui_file r]; set gen [read $fh]; close $fh
set idx [string first "proc update_PARAM_VALUE." $gen]
set fh [open [file join [file dirname [info script]] xgui_template.tcl] r]; set tmpl [read $fh]; close $fh
set fh [open $xgui_file w]; puts -nonewline $fh $tmpl; puts $fh ""; puts -nonewline $fh [string range $gen $idx end]; close $fh

ipx::update_checksums $core
set integ [ipx::check_integrity -quiet $core]
puts "INTEGRITY: $integ"
ipx::save_core $core
puts "VLNV: [get_property VLNV $core]"
foreach b [ipx::get_bus_interfaces -of_objects $core] {
    set ps {}
    foreach bp [ipx::get_bus_parameters -of_objects $b] { lappend ps "[get_property name $bp]=[get_property value $bp]" }
    puts "BUSIF: [get_property name $b] mode=[get_property interface_mode $b] type=[get_property bus_type_vlnv $b] enable=[get_property enablement_dependency $b] $ps"
}
puts "PACKAGED"
