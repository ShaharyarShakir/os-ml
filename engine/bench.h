/*
 * Measurement harness, shared by the Linux and (later) bare-metal builds.
 * No libc: the caller provides every buffer and prints the results.
 */
#ifndef BENCH_H
#define BENCH_H

#include "engine.h"

/*
 * Read the time stamp counter (TSC) at the start and at the end of a measured
 * region. Work inside the region must not move outside the two reads.
 * Written by the project owner, in timing.c.
 */
uint64_t timer_start(void);
uint64_t timer_stop(void);

/*
 * Time n forward passes, one by one, after `warmup` untimed passes. Pass k
 * uses test input k modulo n_samples. ticks receives n values.
 */
void bench_forward(const struct mlp *model, const struct testset *set,
                   float *hidden, float *y, size_t warmup, size_t n,
                   uint64_t *ticks);

/* Time n empty regions, which shows the cost of the timer itself. */
void bench_empty(size_t warmup, size_t n, uint64_t *ticks);

/*
 * A fixed amount of work for measuring CPU use and energy from outside: run
 * `passes` forward passes back to back. Returns the TSC ticks taken.
 */
uint64_t bench_loop(const struct mlp *model, const struct testset *set,
                    float *hidden, float *y, size_t passes);

/*
 * Passes run, in every environment, before any latency timing, so that each
 * starts after the same stretch of work and the processor has sped up.
 */
#define CONDITION_PASSES 200000

/* Passes in that loop. Every environment must do the same work. */
#define LOOP_PASSES 2000000

/* Result of running every test input once. */
struct check {
    uint32_t correct;     /* predictions equal to the true label */
    uint32_t disagree;    /* predictions differing from PyTorch's */
    uint32_t output_hash; /* FNV-1a over the bytes of every output */
    float max_diff;       /* largest difference from a PyTorch output */
};

void bench_check(const struct mlp *model, const struct testset *set,
                 float *hidden, float *y, struct check *result);

/*
 * The raw report, the same text on every platform. `emit` writes a string;
 * the platform decides where it goes. In report.c.
 */
typedef void (*emit_fn)(void *context, const char *text);

void report_value(emit_fn emit, void *context, const char *key,
                  uint64_t value);
void report_check(emit_fn emit, void *context, const struct check *check);
void report_columns(emit_fn emit, void *context);
void report_ticks(emit_fn emit, void *context, const char *kind,
                  const uint64_t *ticks, size_t n);

#endif
