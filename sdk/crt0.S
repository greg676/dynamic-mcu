/*
 * crt0.S — Minimal RV32IM startup & trap vector for dynamic_mcu (VexRiscv_Debug)
 *
 * Linked at DDR3 base 0x40000000 for LiteX serialboot or OpenOCD/GDB JTAG load.
 */

.section .text.start, "ax"
.global _start
.type _start, @function

_start:
    /* Disable global interrupts during startup */
    csrci   mstatus, 8

    /* Initialize stack pointer from linker.ld */
    la      sp, _stack_top

    /* Install 4-byte aligned direct trap vector */
    la      t0, _trap_vector
    csrw    mtvec, t0

    /* Clear .bss */
    la      t0, _bss_start
    la      t1, _bss_end
1:
    bgeu    t0, t1, 2f
    sw      zero, 0(t0)
    addi    t0, t0, 4
    j       1b
2:
    /* Enter C main() */
    call    main

    /* Halt if main() ever returns */
3:
    j       3b

.size _start, . - _start

/* -------------------------------------------------------------------------- */
/* Trap / interrupt vector                                                    */
/* -------------------------------------------------------------------------- */

.section .text.trap, "ax"
.balign 4
.global _trap_vector
.type _trap_vector, @function

_trap_vector:
    addi    sp, sp, -64
    sw      ra,   0(sp)
    sw      t0,   4(sp)
    sw      t1,   8(sp)
    sw      t2,  12(sp)
    sw      t3,  16(sp)
    sw      t4,  20(sp)
    sw      t5,  24(sp)
    sw      t6,  28(sp)
    sw      a0,  32(sp)
    sw      a1,  36(sp)
    sw      a2,  40(sp)
    sw      a3,  44(sp)
    sw      a4,  48(sp)
    sw      a5,  52(sp)
    sw      a6,  56(sp)
    sw      a7,  60(sp)

    csrr    a0, mcause
    call    dynamic_mcu_trap_handler

    lw      ra,   0(sp)
    lw      t0,   4(sp)
    lw      t1,   8(sp)
    lw      t2,  12(sp)
    lw      t3,  16(sp)
    lw      t4,  20(sp)
    lw      t5,  24(sp)
    lw      t6,  28(sp)
    lw      a0,  32(sp)
    lw      a1,  36(sp)
    lw      a2,  40(sp)
    lw      a3,  44(sp)
    lw      a4,  48(sp)
    lw      a5,  52(sp)
    lw      a6,  56(sp)
    lw      a7,  60(sp)
    addi    sp, sp, 64
    mret

.size _trap_vector, . - _trap_vector

/* Weak default trap handler if the application does not define one */
.weak dynamic_mcu_trap_handler
.type dynamic_mcu_trap_handler, @function
dynamic_mcu_trap_handler:
    ret
.size dynamic_mcu_trap_handler, . - dynamic_mcu_trap_handler
