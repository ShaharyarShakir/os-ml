/*
 * The two timer functions. Written by the project owner.
 * What they must do is described in bench.h.
 *
 * This file is #included by bench.c; do not compile it on its own.
 */
#include <x86intrin.h>

uint64_t timer_start(void)
{
    __asm__ __volatile__("" ::: "memory");
    _mm_lfence();                   /* finish earlier work */
    uint64_t ticks = __rdtsc();
    _mm_lfence();                   /* read before the work starts */
    __asm__ __volatile__("" ::: "memory");
    return ticks;
}

uint64_t timer_stop(void)
{
    unsigned int cpu_id;            /* required by rdtscp, not used */
    __asm__ __volatile__("" ::: "memory");
    uint64_t ticks = __rdtscp(&cpu_id);  /* waits for the work */
    _mm_lfence();                   /* hold back later work */
    __asm__ __volatile__("" ::: "memory");
    return ticks;
}