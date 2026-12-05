/*
 * Shared inference engine, used by the Linux and (later) bare-metal builds.
 *
 * No libc, no malloc, no file access: the caller reads the files into memory
 * and provides every buffer. Only the two headers below are used, and the
 * compiler itself supplies them.
 */
#ifndef ENGINE_H
#define ENGINE_H

#include <stddef.h>
#include <stdint.h>

/* A parsed model. The pointers point into the caller's file buffer. */
struct mlp {
    size_t n_in, n_hidden, n_out;
    const float *w1; /* n_hidden x n_in, row by row */
    const float *b1; /* n_hidden */
    const float *w2; /* n_out x n_hidden, row by row */
    const float *b2; /* n_out */
};

/* A parsed test file. The pointers point into the caller's file buffer. */
struct testset {
    size_t n_samples, n_in, n_out;
    const float *inputs;    /* n_samples x n_in */
    const float *outputs;   /* n_samples x n_out, computed by PyTorch */
    const uint32_t *labels; /* n_samples */
};

/*
 * Parse a whole file held in memory. `data` must be 4-byte aligned and must
 * stay alive while the result is used. Return 0 on success, -1 if the data is
 * not a valid file.
 */
int mlp_parse(struct mlp *model, const void *data, size_t size);
int testset_parse(struct testset *set, const void *data, size_t size);

/*
 * Run one input through the network.
 * x: n_in values. hidden: scratch space, n_hidden values. y: n_out values.
 */
void mlp_forward(const struct mlp *model, const float *x, float *hidden,
                 float *y);

/* The three kernels, in kernels.c. */

/* y = W x + b, where W has n_out rows and n_in columns, stored row by row. */
void linear(const float *w, const float *b, const float *x, float *y,
            size_t n_in, size_t n_out);

/* Replace every negative value with zero, in place. */
void relu(float *x, size_t n);

/* Index of the largest value (the first one if tied). n must be at least 1. */
size_t argmax(const float *x, size_t n);

#endif
