// ptv2_stage3_top.v - Alchitry Pt V2 (PT_ALPHA, xc7a100tfgg484-2) board wrapper
// for Stage 3: packaged greg676:user:dynamic_mcu:1.0 + AMD axi_dma + axi_gpio
// inside the IP Integrator block design mcu_bd.
//
// All Pt V2 board pins live here and in ptv2_stage3.xdc; the IP itself has none.
//   - The MCU UART TX is mirrored to the FTDI console (AA21) and the probe UART
//     (Bank C J6 / Br Wide A9 = D16).
//   - UART RX from the FTDI (AA20) and the probe (A11 = E16, pulled up) are
//     AND-combined, so either console can type while the other idles high.
`timescale 1ns / 1ps

module ptv2_stage3_top (
    input  wire        clk100,
    input  wire        cpu_reset_n,

    output wire        ftdi_uart_tx,
    input  wire        ftdi_uart_rx,
    output wire        probe_uart_tx,
    input  wire        probe_uart_rx,

    input  wire        jtag_tck,
    input  wire        jtag_tms,
    input  wire        jtag_tdi,
    output wire        jtag_tdo,

    output wire [7:0]  leds,

    output wire [13:0] ddram_a,
    output wire [2:0]  ddram_ba,
    output wire        ddram_cas_n,
    output wire        ddram_cke,
    output wire        ddram_clk_n,
    output wire        ddram_clk_p,
    output wire        ddram_cs_n,
    output wire [1:0]  ddram_dm,
    inout  wire [15:0] ddram_dq,
    inout  wire [1:0]  ddram_dqs_n,
    inout  wire [1:0]  ddram_dqs_p,
    output wire        ddram_odt,
    output wire        ddram_ras_n,
    output wire        ddram_reset_n,
    output wire        ddram_we_n
);

    wire uart_tx;
    wire uart_rx = ftdi_uart_rx & probe_uart_rx;

    assign ftdi_uart_tx  = uart_tx;
    assign probe_uart_tx = uart_tx;

    mcu_bd_wrapper mcu_bd_i (
        .clk100        (clk100),
        .cpu_reset_n   (cpu_reset_n),
        .uart_tx       (uart_tx),
        .uart_rx       (uart_rx),
        .jtag_tck      (jtag_tck),
        .jtag_tms      (jtag_tms),
        .jtag_tdi      (jtag_tdi),
        .jtag_tdo      (jtag_tdo),
        .leds          (leds),
        .ddram_a       (ddram_a),
        .ddram_ba      (ddram_ba),
        .ddram_cas_n   (ddram_cas_n),
        .ddram_cke     (ddram_cke),
        .ddram_clk_n   (ddram_clk_n),
        .ddram_clk_p   (ddram_clk_p),
        .ddram_cs_n    (ddram_cs_n),
        .ddram_dm      (ddram_dm),
        .ddram_dq      (ddram_dq),
        .ddram_dqs_n   (ddram_dqs_n),
        .ddram_dqs_p   (ddram_dqs_p),
        .ddram_odt     (ddram_odt),
        .ddram_ras_n   (ddram_ras_n),
        .ddram_reset_n (ddram_reset_n),
        .ddram_we_n    (ddram_we_n)
    );

endmodule
