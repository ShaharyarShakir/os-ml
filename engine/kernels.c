/*
 * The three kernels. Written by the project owner.
 * What each one must do is described in engine.h.
 *
 * This file is #included by engine.c; do not compile it on its own.
 */

void linear(const float *w, const float *b, const float *x, float *y,
            size_t n_in, size_t n_out)
{
    for (size_t i = 0; i < n_out; i++) {
    const float *row = w + i * n_in;
    float sum = 0.0f;
    for (size_t j = 0; j < n_in; j++)
        sum += row[j] * x[j];
    y[i] = sum + b[i];
}
}

void relu(float *x, size_t n)
{
    for (size_t i = 0; i < n; i++)
    if (x[i] < 0.0f)
        x[i] = 0.0f;
}

size_t argmax(const float *x, size_t n)
{
    size_t best = 0;
for (size_t i = 1; i < n; i++)
    if (x[i] > x[best])
        best = i;
return best;
}
