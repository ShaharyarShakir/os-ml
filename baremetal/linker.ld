/*
 * Memory layout of the kernel, adapted from the owner's tiny-kernel project.
 * Limine requires the kernel at 0xffffffff80000000 or above. Code, constants
 * and data get separate page-aligned segments with different permissions.
 */
OUTPUT_FORMAT(elf64-x86-64)
ENTRY(kmain)

PHDRS
{
    limine_requests PT_LOAD FLAGS(0x06); /* RW- */
    text            PT_LOAD FLAGS(0x05); /* R-X */
    rodata          PT_LOAD FLAGS(0x04); /* R-- */
    data            PT_LOAD FLAGS(0x06); /* RW- */
}

SECTIONS
{
    . = 0xffffffff80000000;

    /* The markers must enclose every request, in this order. */
    .limine_requests : {
        KEEP(*(.limine_requests_start))
        KEEP(*(.limine_requests))
        KEEP(*(.limine_requests_end))
    } :limine_requests

    . = ALIGN(CONSTANT(MAXPAGESIZE));
    .text : { *(.text .text.*) } :text

    . = ALIGN(CONSTANT(MAXPAGESIZE));
    .rodata : { *(.rodata .rodata.*) } :rodata

    . = ALIGN(CONSTANT(MAXPAGESIZE));
    .data : { *(.data .data.*) } :data

    .bss : {
        *(.bss .bss.*)
        *(COMMON)
    } :data

    /DISCARD/ : {
        *(.eh_frame*)
        *(.note .note.*)
    }
}
