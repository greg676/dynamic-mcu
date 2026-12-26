# Bare-metal RV32IM Makefile for dynamic_mcu (Vitis 2025.2 RISC-V GCC)
#
# Usage:
#   make            # builds hello_dma_irq.elf and hello_dma_irq.bin
#   make clean      # removes build artifacts

CROSS_COMPILE ?= /home/greg-jack/Xilinx/2025.2/gnu/riscv/lin/bin/riscv64-unknown-elf-
CC      := $(CROSS_COMPILE)gcc
OBJCOPY := $(CROSS_COMPILE)objcopy
SIZE    := $(CROSS_COMPILE)size

CFLAGS  := -march=rv32im_zicsr -mabi=ilp32 -Os -Wall -Wextra -Werror \
           -ffreestanding -fno-builtin -fdata-sections -ffunction-sections \
           -Iinclude
LDFLAGS := -march=rv32im_zicsr -mabi=ilp32 -nostdlib -T linker.ld -Wl,--gc-sections -Wl,--no-warn-rwx-segments

TARGET  := hello_dma_irq
OBJS    := crt0.o examples/hello_dma_irq.o

.PHONY: all clean

all: $(TARGET).elf $(TARGET).bin
	$(SIZE) $(TARGET).elf

%.o: %.S
	$(CC) $(CFLAGS) -c $< -o $@

%.o: %.c include/dynamic_mcu.h include/dynamic_periph.h
	$(CC) $(CFLAGS) -c $< -o $@

$(TARGET).elf: $(OBJS) linker.ld
	$(CC) $(LDFLAGS) $(OBJS) -lgcc -o $@

$(TARGET).bin: $(TARGET).elf
	$(OBJCOPY) -O binary $< $@

clean:
	rm -f $(OBJS) $(TARGET).elf $(TARGET).bin
