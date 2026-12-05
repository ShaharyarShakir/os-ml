/*
 * Linux front end: load the files, run every test input through the engine,
 * and compare the results with the PyTorch outputs stored in the test file.
 *
 * usage: os-ml-linux MODEL TESTSET [OUTPUTS]
 *        os-ml-linux bench ...   (see bench_main.c)
 *   OUTPUTS, if given, receives the raw float32 outputs, sample by sample.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../../engine/engine.h"
#include "linux.h"

void *read_file(const char *path, size_t *size)
{
    FILE *f = fopen(path, "rb");
    if (f == NULL) {
        perror(path);
        return NULL;
    }

    void *data = NULL;
    long length = -1;
    if (fseek(f, 0, SEEK_END) == 0)
        length = ftell(f);
    if (length > 0 && fseek(f, 0, SEEK_SET) == 0)
        data = malloc((size_t)length);
    if (data != NULL && fread(data, 1, (size_t)length, f) != (size_t)length) {
        free(data);
        data = NULL;
    }
    fclose(f);

    if (data == NULL)
        fprintf(stderr, "%s: could not read the file\n", path);
    else
        *size = (size_t)length;
    return data;
}

int main(int argc, char **argv)
{
    if (argc > 1 && strcmp(argv[1], "bench") == 0)
        return bench_main(argc - 1, argv + 1);

    if (argc != 3 && argc != 4) {
        fprintf(stderr, "usage: %s MODEL TESTSET [OUTPUTS]\n", argv[0]);
        return 2;
    }

    int status = 1;
    size_t model_size = 0, test_size = 0;
    void *model_data = read_file(argv[1], &model_size);
    void *test_data = read_file(argv[2], &test_size);
    float *hidden = NULL;
    float *y = NULL;
    FILE *out = NULL;
    struct mlp model;
    struct testset set;

    if (model_data == NULL || test_data == NULL)
        goto done;
    if (mlp_parse(&model, model_data, model_size) != 0) {
        fprintf(stderr, "%s: not a valid model file\n", argv[1]);
        goto done;
    }
    if (testset_parse(&set, test_data, test_size) != 0) {
        fprintf(stderr, "%s: not a valid test file\n", argv[2]);
        goto done;
    }
    if (set.n_in != model.n_in || set.n_out != model.n_out) {
        fprintf(stderr, "model and test file sizes do not match\n");
        goto done;
    }

    hidden = calloc(model.n_hidden, sizeof *hidden);
    y = calloc(model.n_out, sizeof *y);
    if (hidden == NULL || y == NULL) {
        fprintf(stderr, "out of memory\n");
        goto done;
    }
    if (argc == 4 && (out = fopen(argv[3], "wb")) == NULL) {
        perror(argv[3]);
        goto done;
    }

    size_t correct = 0, disagree = 0;
    float max_diff = 0.0f;

    for (size_t i = 0; i < set.n_samples; i++) {
        const float *x = set.inputs + i * set.n_in;
        const float *expected = set.outputs + i * set.n_out;

        mlp_forward(&model, x, hidden, y);

        size_t predicted = argmax(y, model.n_out);
        if (predicted == set.labels[i])
            correct++;
        if (predicted != argmax(expected, set.n_out))
            disagree++;

        for (size_t j = 0; j < set.n_out; j++) {
            float diff = y[j] - expected[j];
            if (diff < 0.0f)
                diff = -diff;
            /* diff != diff is true only for NaN, which must not be hidden. */
            if (diff > max_diff || diff != diff)
                max_diff = diff;
        }

        if (out != NULL &&
            fwrite(y, sizeof *y, model.n_out, out) != model.n_out) {
            perror(argv[3]);
            goto done;
        }
    }

    printf("samples: %zu\n", set.n_samples);
    printf("correct: %zu\n", correct);
    printf("predictions differing from PyTorch: %zu\n", disagree);
    printf("largest output difference: %.3g\n", (double)max_diff);
    status = 0;

done:
    if (out != NULL && fclose(out) != 0) {
        perror(argv[3]);
        status = 1;
    }
    free(y);
    free(hidden);
    free(test_data);
    free(model_data);
    return status;
}
