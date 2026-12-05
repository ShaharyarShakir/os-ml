/*
 * usage: os-ml-linux bench MODEL TESTSET OUTPUT [SAMPLES [WARMUP [PASSES]]]
 *
 * Writes one run's raw measurements to OUTPUT as text: "# key: value" lines,
 * then a CSV table of TSC ticks. All statistics are computed elsewhere.
 */
/* For clock_gettime, CLOCK_MONOTONIC_RAW and sched_getcpu. */
#define _GNU_SOURCE

#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>
#include <xmmintrin.h>

#include "../../engine/bench.h"
#include "linux.h"

#define DEFAULT_SAMPLES 10000
#define DEFAULT_WARMUP 1000
#define MAX_COUNT 10000000

/* How long to compare the TSC with the operating system clock. */
#define CALIBRATION_NS 200000000

static int64_t now_ns(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC_RAW, &t);
    return (int64_t)t.tv_sec * 1000000000 + t.tv_nsec;
}

/* TSC ticks per second, or 0 if the counter does not appear to advance. */
static double measure_tsc_hz(void)
{
    int64_t begin_ns = now_ns();
    uint64_t begin = timer_start();
    int64_t elapsed;
    do {
        elapsed = now_ns() - begin_ns;
    } while (elapsed < CALIBRATION_NS);
    uint64_t end = timer_stop();

    return end > begin ? (double)(end - begin) * 1e9 / (double)elapsed : 0.0;
}

/*
 * Peak resident memory of this program in KiB, or 0 if unknown. getrusage is
 * not used: its maximum survives exec, so it can report the size of whatever
 * process launched this one.
 */
static uint64_t peak_rss_kib(void)
{
    FILE *f = fopen("/proc/self/status", "r");
    if (f == NULL)
        return 0;

    char line[128];
    unsigned long long kib = 0;
    while (fgets(line, sizeof line, f) != NULL)
        if (sscanf(line, "VmHWM: %llu", &kib) == 1)
            break;
    fclose(f);
    return kib;
}

static int parse_count(const char *text, size_t minimum, size_t *count)
{
    char *rest;
    unsigned long long value = strtoull(text, &rest, 10);
    if (rest == text || *rest != '\0' || text[0] == '-' || value < minimum ||
        value > MAX_COUNT)
        return -1;
    *count = (size_t)value;
    return 0;
}

/* Tell the host that a phase starts or ends, and make sure it has left. */
static void marker(const char *text)
{
    puts(text);
    fflush(stdout);
    if (isatty(STDOUT_FILENO))
        tcdrain(STDOUT_FILENO); /* wait for the serial port */
}

/* Where the shared report writer sends its text on Linux. */
static void emit_file(void *context, const char *text)
{
    fputs(text, context);
}

int bench_main(int argc, char **argv)
{
    size_t samples = DEFAULT_SAMPLES, warmup = DEFAULT_WARMUP;

    size_t passes = LOOP_PASSES;

    if (argc < 4 || argc > 7 ||
        (argc > 4 && parse_count(argv[4], 1, &samples) != 0) ||
        (argc > 5 && parse_count(argv[5], 0, &warmup) != 0) ||
        (argc > 6 && parse_count(argv[6], 1, &passes) != 0)) {
        fprintf(stderr,
                "usage: os-ml-linux bench MODEL TESTSET OUTPUT "
                "[SAMPLES [WARMUP [PASSES]]]\n");
        return 2;
    }

    int status = 1;
    size_t model_size = 0, test_size = 0;
    void *model_data = NULL, *test_data = NULL;
    float *hidden = NULL, *y = NULL;
    uint64_t *forward = NULL, *empty = NULL;
    struct mlp model;
    struct testset set;

    /*
     * Model loading: from opening the file to a model ready to use. Parsing is
     * also timed alone, because that part exists on bare metal too.
     */
    uint64_t load_start = timer_start();
    model_data = read_file(argv[1], &model_size);
    uint64_t parse_start = timer_start();
    int parsed = model_data == NULL
                     ? -1
                     : mlp_parse(&model, model_data, model_size);
    uint64_t parse_ticks = timer_stop() - parse_start;
    uint64_t load_ticks = timer_stop() - load_start;

    if (parsed != 0) {
        fprintf(stderr, "%s: could not load the model\n", argv[1]);
        goto done;
    }
    test_data = read_file(argv[2], &test_size);
    if (test_data == NULL ||
        testset_parse(&set, test_data, test_size) != 0 ||
        set.n_in != model.n_in || set.n_out != model.n_out) {
        fprintf(stderr, "%s: not a matching test file\n", argv[2]);
        goto done;
    }

    hidden = malloc(model.n_hidden * sizeof *hidden);
    y = malloc(model.n_out * sizeof *y);
    forward = malloc(samples * sizeof *forward);
    empty = malloc(samples * sizeof *empty);
    if (hidden == NULL || y == NULL || forward == NULL || empty == NULL) {
        fprintf(stderr, "out of memory\n");
        goto done;
    }
    /*
     * Write to the result arrays now. Linux only gives a page of memory to a
     * program when it is first touched, and that must not happen while timing.
     */
    memset(forward, 0xff, samples * sizeof *forward);
    memset(empty, 0xff, samples * sizeof *empty);

    double tsc_hz = measure_tsc_hz();
    if (tsc_hz <= 0.0) {
        fprintf(stderr, "the timer does not advance; see engine/timing.c\n");
        goto done;
    }

    int cpu_before = sched_getcpu();
    bench_loop(&model, &set, hidden, y, CONDITION_PASSES);
    bench_empty(warmup, samples, empty);
    bench_forward(&model, &set, hidden, y, warmup, samples, forward);
    int cpu_after = sched_getcpu();

    struct check check;
    bench_check(&model, &set, hidden, y, &check);

    marker("OSML-LOOP-BEGIN");
    uint64_t loop_ticks = bench_loop(&model, &set, hidden, y, passes);
    marker("OSML-LOOP-END");

    uint64_t peak_kib = peak_rss_kib();

    /* "x" makes fopen fail if the file exists: raw data is not overwritten. */
    FILE *f = fopen(argv[3], "wx");
    if (f == NULL) {
        perror(argv[3]);
        goto done;
    }
    report_value(emit_file, f, "tsc_hz", (uint64_t)tsc_hz);
    report_value(emit_file, f, "samples", samples);
    report_value(emit_file, f, "warmup", warmup);
    report_value(emit_file, f, "parse_ticks", parse_ticks);
    report_value(emit_file, f, "load_ticks", load_ticks);
    /* Includes the result arrays. */
    report_value(emit_file, f, "peak_rss_kib", peak_kib);
    report_value(emit_file, f, "cpu_before", (uint64_t)cpu_before);
    report_value(emit_file, f, "cpu_after", (uint64_t)cpu_after);
    report_value(emit_file, f, "mxcsr", _mm_getcsr());
    report_check(emit_file, f, &check);
    report_value(emit_file, f, "loop_passes", passes);
    report_value(emit_file, f, "loop_ticks", loop_ticks);
    report_columns(emit_file, f);
    report_ticks(emit_file, f, "empty", empty, samples);
    report_ticks(emit_file, f, "forward", forward, samples);

    int write_failed = ferror(f);
    if (fclose(f) != 0 || write_failed) {
        fprintf(stderr, "%s: write failed\n", argv[3]);
        goto done;
    }
    status = 0;

done:
    free(empty);
    free(forward);
    free(y);
    free(hidden);
    free(test_data);
    free(model_data);
    return status;
}
