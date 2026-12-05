/*
 * The measurement loops. A platform build includes this file after engine.c,
 * so the compiler sees the loop, the timer and the engine together.
 */
#include "bench.h"

#include "timing.c"
#include "report.c"

void bench_forward(const struct mlp *model, const struct testset *set,
                   float *hidden, float *y, size_t warmup, size_t n,
                   uint64_t *ticks)
{
    /* k counts all passes; those below `warmup` are run but not recorded. */
    for (size_t k = 0; k < warmup + n; k++) {
        const float *x = set->inputs + (k % set->n_samples) * set->n_in;

        uint64_t start = timer_start();
        mlp_forward(model, x, hidden, y);
        uint64_t stop = timer_stop();

        if (k >= warmup)
            ticks[k - warmup] = stop - start;
    }
}

void bench_empty(size_t warmup, size_t n, uint64_t *ticks)
{
    for (size_t k = 0; k < warmup + n; k++) {
        uint64_t start = timer_start();
        uint64_t stop = timer_stop();

        if (k >= warmup)
            ticks[k - warmup] = stop - start;
    }
}

void bench_check(const struct mlp *model, const struct testset *set,
                 float *hidden, float *y, struct check *result)
{
    result->correct = 0;
    result->disagree = 0;
    result->output_hash = 2166136261u; /* FNV-1a starting value */
    result->max_diff = 0.0f;

    for (size_t i = 0; i < set->n_samples; i++) {
        const float *x = set->inputs + i * set->n_in;
        const float *expected = set->outputs + i * set->n_out;

        mlp_forward(model, x, hidden, y);

        size_t predicted = argmax(y, model->n_out);
        if (predicted == set->labels[i])
            result->correct++;
        if (predicted != argmax(expected, set->n_out))
            result->disagree++;

        for (size_t j = 0; j < set->n_out; j++) {
            float diff = y[j] - expected[j];
            if (diff < 0.0f)
                diff = -diff;
            /* diff != diff is true only for NaN, which must not be hidden. */
            if (diff > result->max_diff || diff != diff)
                result->max_diff = diff;
        }

        const unsigned char *bytes = (const unsigned char *)y;
        for (size_t j = 0; j < model->n_out * sizeof *y; j++)
            result->output_hash = (result->output_hash ^ bytes[j]) * 16777619u;
    }
}

uint64_t bench_loop(const struct mlp *model, const struct testset *set,
                    float *hidden, float *y, size_t passes)
{
    uint64_t start = timer_start();
    for (size_t k = 0; k < passes; k++) {
        const float *x = set->inputs + (k % set->n_samples) * set->n_in;

        mlp_forward(model, x, hidden, y);
        /* Compiler barrier: the results count as used on every pass. */
        __asm__ __volatile__("" ::: "memory");
    }
    return timer_stop() - start;
}
