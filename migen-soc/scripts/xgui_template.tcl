# dynamic_mcu configuration wizard (Vivado IP Integrator).
# Generated/installed by migen-soc/scripts/package_vivado_ip.py.

proc init_gui { IPINST } {
  ipgui::add_param $IPINST -name "Component_Name"

  set pg_clk [ipgui::add_page $IPINST -name "Clock / Reset" -layout vertical]
  ipgui::add_static_text $IPINST -name "clk_txt" -parent $pg_clk -text "sys_clk (default 100 MHz) and active-low sys_rst_n. DDR3 clocks (4x, 4x 90 deg, 200 MHz IDELAY) are generated inside the core."
  ipgui::add_param $IPINST -name "SYS_CLK_FREQ_HZ" -parent $pg_clk -widget textEdit

  set pg_cpu [ipgui::add_page $IPINST -name "CPU and Debug JTAG" -layout vertical]
  ipgui::add_static_text $IPINST -name "cpu_txt" -parent $pg_cpu -text "VexRiscv standard+debug. External JTAG (TCK oversampled by sys_clk) reaches the debug bus through the JTAG-to-Wishbone bridge."
  ipgui::add_param $IPINST -name "ENABLE_JTAG" -parent $pg_cpu -widget checkBox

  set pg_mem [ipgui::add_page $IPINST -name "Memory / DDR3" -layout vertical]
  ipgui::add_param $IPINST -name "ENABLE_DDR3" -parent $pg_mem -widget checkBox
  ipgui::add_static_text $IPINST -name "mem_txt" -parent $pg_mem -text "DDR3 (x16, 256 MiB) on the ddram_* ports, CPU main RAM at 0x40000000. S_AXI_DDR addresses DDR3 at 0x40000000-0x4FFFFFFF."

  set pg_axi [ipgui::add_page $IPINST -name "AXI and DMA Interfaces" -layout vertical]
  set grp_s [ipgui::add_group $IPINST -name "S_AXI_DDR (AXI4 slave to DDR3)" -parent $pg_axi]
  ipgui::add_param $IPINST -name "ENABLE_S_AXI_DDR" -parent $grp_s -widget checkBox
  set w [ipgui::add_param $IPINST -name "S_AXI_DDR_DATA_WIDTH" -parent $grp_s -widget comboBox]
  set_property tooltip "Data width of the generated core. Changing it requires regenerating the core." $w
  ipgui::add_param $IPINST -name "S_AXI_DDR_ID_WIDTH" -parent $grp_s -widget textEdit
  set grp_m [ipgui::add_group $IPINST -name "M_AXI_DP (AXI4-Lite master)" -parent $pg_axi]
  ipgui::add_param $IPINST -name "ENABLE_M_AXI_DP" -parent $grp_m -widget checkBox
  ipgui::add_static_text $IPINST -name "mdp_txt" -parent $grp_m -text "CPU peripheral window 0x80000000-0x83FFFFFF (64 MiB), presented on M_AXI_DP as offsets 0x00000000-0x03FFFFFF."
  set grp_d [ipgui::add_group $IPINST -name "DMA" -parent $pg_axi]
  ipgui::add_param $IPINST -name "ENABLE_AXIS_DMA" -parent $grp_d -widget checkBox
  ipgui::add_param $IPINST -name "ENABLE_COPY_DMA" -parent $grp_d -widget checkBox

  set pg_per [ipgui::add_page $IPINST -name "Peripherals" -layout vertical]
  ipgui::add_param $IPINST -name "ENABLE_UART" -parent $pg_per -widget checkBox
  ipgui::add_param $IPINST -name "ENABLE_GPIO" -parent $pg_per -widget checkBox
  ipgui::add_param $IPINST -name "STAGE_ID" -parent $pg_per -widget textEdit
  ipgui::add_static_text $IPINST -name "led_txt" -parent $pg_per -text "leds[0] LED ID: 1 quick blink (100 ms) + 0.5 s off, repeating, leds[1] PLL lock, leds[2] copy DMA done, leds[3] spare, leds[7:4] STAGE_ID (leds[4] = LSB)."
  ipgui::add_param $IPINST -name "ENABLE_EXT_IRQ" -parent $pg_per -widget checkBox
  ipgui::add_static_text $IPINST -name "irq_txt" -parent $pg_per -text "8-bit active-high level-sensitive external interrupt bus ext_irq[7:0] (EventManager CSRs ext_irq_ev_status/pending/enable, tied 0 if unconnected)."
}
