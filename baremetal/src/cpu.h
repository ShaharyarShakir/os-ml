/* The few processor operations the kernel needs. */
#ifndef CPU_H
#define CPU_H

#include <stdint.h>

/*
 * Allow floating-point (SSE) instructions. Until this runs, executing one
 * raises an exception, and with no exception handlers the machine resets.
 */
void cpu_enable_sse(void);

/* Leave QEMU through its "isa-debug-exit" device; halt if that is missing. */
_Noreturn void cpu_exit(uint8_t code);

#endif
