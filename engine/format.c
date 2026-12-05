/*
 * Parsers for the binary files documented in ml/export.py.
 * This file is #included by engine.c.
 *
 * Assumes a little-endian CPU (x86_64), so float and u32 data can be used
 * where it lies instead of being copied.
 */

#define HEADER_SIZE 20u
#define FORMAT_VERSION 1u

/* Upper limits, so that the size calculations below cannot overflow. */
#define MAX_WIDTH 4096u
#define MAX_SAMPLES 1000000u

static uint32_t read_u32(const unsigned char *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 |
           (uint32_t)p[3] << 24;
}

/* Check alignment, magic and version, and read the three sizes. */
static int read_header(const void *data, size_t size, const char *magic,
                       uint32_t dims[3])
{
    const unsigned char *bytes = data;

    if ((uintptr_t)data % sizeof(float) != 0 || size < HEADER_SIZE)
        return -1;
    for (int i = 0; i < 4; i++)
        if (bytes[i] != (unsigned char)magic[i])
            return -1;
    if (read_u32(bytes + 4) != FORMAT_VERSION)
        return -1;
    for (int i = 0; i < 3; i++)
        dims[i] = read_u32(bytes + 8 + 4 * i);
    return 0;
}

static int valid_width(uint32_t n)
{
    return n >= 1 && n <= MAX_WIDTH;
}

int mlp_parse(struct mlp *model, const void *data, size_t size)
{
    uint32_t d[3]; /* n_in, n_hidden, n_out */

    if (read_header(data, size, "MLP1", d) != 0 || !valid_width(d[0]) ||
        !valid_width(d[1]) || !valid_width(d[2]))
        return -1;

    size_t n_in = d[0], n_hidden = d[1], n_out = d[2];
    size_t count = n_hidden * n_in + n_hidden + n_out * n_hidden + n_out;
    if (size != HEADER_SIZE + count * sizeof(float))
        return -1;

    const float *p =
        (const float *)((const unsigned char *)data + HEADER_SIZE);

    model->n_in = n_in;
    model->n_hidden = n_hidden;
    model->n_out = n_out;
    model->w1 = p;
    model->b1 = model->w1 + n_hidden * n_in;
    model->w2 = model->b1 + n_hidden;
    model->b2 = model->w2 + n_out * n_hidden;
    return 0;
}

int testset_parse(struct testset *set, const void *data, size_t size)
{
    uint32_t d[3]; /* n_samples, n_in, n_out */

    if (read_header(data, size, "TST1", d) != 0 || d[0] < 1 ||
        d[0] > MAX_SAMPLES || !valid_width(d[1]) || !valid_width(d[2]))
        return -1;

    size_t n_samples = d[0], n_in = d[1], n_out = d[2];
    size_t n_floats = n_samples * (n_in + n_out);
    if (size != HEADER_SIZE + n_floats * sizeof(float) +
                    n_samples * sizeof(uint32_t))
        return -1;

    const float *p =
        (const float *)((const unsigned char *)data + HEADER_SIZE);

    set->n_samples = n_samples;
    set->n_in = n_in;
    set->n_out = n_out;
    set->inputs = p;
    set->outputs = set->inputs + n_samples * n_in;
    set->labels = (const uint32_t *)(set->outputs + n_samples * n_out);
    return 0;
}
