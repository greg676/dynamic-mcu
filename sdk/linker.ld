/*
 * linker.ld — Bare-metal DDR3 linker script for dynamic_mcu (256 MiB DDR3 @ 0x40000000)
 *
 * Keeps code + stack in the first 16 MiB (0x40000000..0x40FFFFFF), leaving
 * 0x41000000..0x4FFFFFFF (240 MiB) free for DMA buffers and audio/SDIO pools.
 */

OUTPUT_ARCH(riscv)
ENTRY(_start)

MEMORY
{
    MAIN_RAM (rwx) : ORIGIN = 0x40000000, LENGTH = 256M
}

SECTIONS
{
    .text : {
        KEEP(*(.text.start))
        *(.text.trap)
        *(.text .text.*)
        *(.rodata .rodata.*)
    } > MAIN_RAM

    .data : ALIGN(4) {
        *(.data .data.*)
        *(.sdata .sdata.*)
    } > MAIN_RAM

    .bss (NOLOAD) : ALIGN(4) {
        _bss_start = .;
        *(.bss .bss.*)
        *(.sbss .sbss.*)
        *(COMMON)
        . = ALIGN(4);
        _bss_end = .;
    } > MAIN_RAM

    /* 16 MiB mark: plenty of stack, leaves 0x41000000..0x4FFFFFFF for DMA */
    PROVIDE(_stack_top = ORIGIN(MAIN_RAM) + 16M);
}
