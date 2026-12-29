/* link.ld: 32 KB of RAM from address 0: code, constants, variables, then free space with the stack growing down from the end. */
ENTRY(_start)
MEMORY { RAM (rwx) : ORIGIN = 0, LENGTH = 32K }
_stack_size = 2K;                       /* the build fails if less than this is left */
_stack_top = ORIGIN(RAM) + LENGTH(RAM);

SECTIONS {
    .text : { KEEP(*(.start)) *(.text .text.*) *(.rodata .rodata.* .srodata .srodata.*) . = ALIGN(4); } > RAM
    _data_load = .;                     /* starting values of the variables, copied to .data by start.S */
    .data _data_load + SIZEOF(.data) : AT(_data_load) {
        _data_start = .;
        *(.data .data.*)
        __global_pointer$ = . + 0x800;
        *(.sdata .sdata.*)
        . = ALIGN(4);
        _data_end = .;
    } > RAM
    .bss (NOLOAD) : ALIGN(4) {
        _bss_start = .;
        *(.sbss .sbss.* .bss .bss.* COMMON)
        . = ALIGN(4);
        _bss_end = .;
    } > RAM
    .stack (NOLOAD) : { . = . + _stack_size; } > RAM
    /DISCARD/ : { *(.comment) *(.riscv.attributes) *(.eh_frame*) *(.note*) }
}
