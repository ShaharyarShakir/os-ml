/*
 * The whole engine as one translation unit (the text the compiler sees in one
 * run). A platform build includes this file, so the engine is compiled with
 * that build's flags and the compiler can inline the kernels.
 */
#include "engine.h"

#include "format.c"
#include "kernels.c"

void mlp_forward(const struct mlp *model, const float *x, float *hidden,
                 float *y)
{
    linear(model->w1, model->b1, x, hidden, model->n_in, model->n_hidden);
    relu(hidden, model->n_hidden);
    linear(model->w2, model->b2, hidden, y, model->n_hidden, model->n_out);
}
