#include "cpu.h"

#include "port.h"

/* CR0 and CR4 are control registers that switch processor features. */
#define CR0_MP (1ul << 1) /* monitor coprocessor */
#define CR0_EM (1ul << 2) /* emulate floating point: must be off */
#define CR0_TS (1ul << 3) /* task switched: must be off */
#define CR4_OSFXSR (1ul << 9)      /* enables SSE instructions */
#define CR4_OSXMMEXCPT (1ul << 10) /* SSE exceptions are reported */

/*
 * MXCSR controls SSE rounding and exceptions. 0x1F80 is the processor default
 * and what Linux gives a new program: round to nearest, exceptions masked,
 * denormal numbers handled exactly.
 */
#define MXCSR_DEFAULT 0x1F80u

/* Must not itself use SSE, since SSE is not enabled yet. */
__attribute__((target("general-regs-only"))) void cpu_enable_sse(void)
{
    unsigned long cr0, cr4;
    uint32_t mxcsr = MXCSR_DEFAULT;

    __asm__ __volatile__("mov %%cr0, %0" : "=r"(cr0));
    cr0 &= ~(CR0_EM | CR0_TS);
    cr0 |= CR0_MP;
    __asm__ __volatile__("mov %0, %%cr0" : : "r"(cr0));

    __asm__ __volatile__("mov %%cr4, %0" : "=r"(cr4));
    cr4 |= CR4_OSFXSR | CR4_OSXMMEXCPT;
    __asm__ __volatile__("mov %0, %%cr4" : : "r"(cr4));

    __asm__ __volatile__("fninit"); /* reset the older x87 unit */
    __asm__ __volatile__("ldmxcsr %0" : : "m"(mxcsr));
}

_Noreturn void cpu_exit(uint8_t code)
{
    outb(0xF4, code);
    for (;;)
        __asm__ __volatile__("cli; hlt");
}
