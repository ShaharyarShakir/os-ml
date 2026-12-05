/*
 * The bare-metal benchmark. Limine loads this kernel and the two data files
 * into memory, already in 64-bit mode with paging on and interrupts off.
 *
 * There is no operating system: no processes, files, heap or interrupts. The
 * "files" are memory the bootloader filled, and every buffer is a fixed array.
 */
#include <stddef.h>
#include <stdint.h>
#include <xmmintrin.h>

#include <limine.h>

#include "../../engine/bench.h"
#include "cpu.h"
#include "serial.h"

/* Must equal the defaults used for the Linux runs (analysis/run.py). */
#define SAMPLES 10000
#define WARMUP 1000

/* Largest layer width the static buffers can hold. */
#define MAX_UNITS 256

/*
 * Limine scans the kernel for these requests and fills in the responses.
 * volatile: they change behind the compiler's back.
 */
__attribute__((used, section(".limine_requests_start")))
static volatile uint64_t requests_start[] = LIMINE_REQUESTS_START_MARKER;

__attribute__((used, section(".limine_requests")))
static volatile uint64_t base_revision[] = LIMINE_BASE_REVISION(6);

__attribute__((used, section(".limine_requests")))
static volatile struct limine_module_request module_request = {
    .id = LIMINE_MODULE_REQUEST_ID,
    .revision = 0,
};

__attribute__((used, section(".limine_requests_end")))
static volatile uint64_t requests_end[] = LIMINE_REQUESTS_END_MARKER;

static float hidden[MAX_UNITS];
static float y[MAX_UNITS];
static uint64_t forward_ticks[SAMPLES];
static uint64_t empty_ticks[SAMPLES];

static void emit_serial(void *context, const char *text)
{
    (void)context;
    serial_write(text);
}

/* The host scripts treat a line starting with PANIC as a failed run. */
static _Noreturn void panic(const char *reason)
{
    serial_write("PANIC: ");
    serial_write(reason);
    serial_write("\n");
    cpu_exit(1);
}

/* noinline: none of this may move above the SSE setup in kmain. */
__attribute__((noinline)) static void run(void)
{
    const struct limine_module_response *modules = module_request.response;
    if (modules == NULL || modules->module_count != 2)
        panic("expected two modules: model and test set");

    const struct limine_file *model_file = modules->modules[0];
    const struct limine_file *test_file = modules->modules[1];
    struct mlp model;
    struct testset set;

    uint64_t parse_start = timer_start();
    int parsed = mlp_parse(&model, model_file->address, model_file->size);
    uint64_t parse_ticks = timer_stop() - parse_start;

    if (parsed != 0)
        panic("not a valid model file");
    if (testset_parse(&set, test_file->address, test_file->size) != 0 ||
        set.n_in != model.n_in || set.n_out != model.n_out)
        panic("not a matching test file");
    if (model.n_hidden > MAX_UNITS || model.n_out > MAX_UNITS)
        panic("model is larger than the static buffers");

    /* Same order as the Linux program: fill, time, then check outputs. */
    for (size_t i = 0; i < SAMPLES; i++)
        forward_ticks[i] = empty_ticks[i] = UINT64_MAX;

    bench_loop(&model, &set, hidden, y, CONDITION_PASSES);
    bench_empty(WARMUP, SAMPLES, empty_ticks);
    bench_forward(&model, &set, hidden, y, WARMUP, SAMPLES, forward_ticks);

    struct check check;
    bench_check(&model, &set, hidden, y, &check);

    /* The host measures CPU time and energy between these two lines. */
    serial_write("OSML-LOOP-BEGIN\n");
    uint64_t loop_ticks = bench_loop(&model, &set, hidden, y, LOOP_PASSES);
    serial_write("OSML-LOOP-END\n");

    serial_write("OSML-BEGIN\n");
    report_value(emit_serial, NULL, "samples", SAMPLES);
    report_value(emit_serial, NULL, "warmup", WARMUP);
    report_value(emit_serial, NULL, "parse_ticks", parse_ticks);
    report_value(emit_serial, NULL, "mxcsr", _mm_getcsr());
    report_check(emit_serial, NULL, &check);
    report_value(emit_serial, NULL, "loop_passes", LOOP_PASSES);
    report_value(emit_serial, NULL, "loop_ticks", loop_ticks);
    report_columns(emit_serial, NULL);
    report_ticks(emit_serial, NULL, "empty", empty_ticks, SAMPLES);
    report_ticks(emit_serial, NULL, "forward", forward_ticks, SAMPLES);
    serial_write("OSML-END\n");
}

_Noreturn void kmain(void);

__attribute__((target("general-regs-only"))) _Noreturn void kmain(void)
{
    serial_init();
    if (!LIMINE_BASE_REVISION_SUPPORTED(base_revision))
        panic("bootloader does not support Limine base revision 6");

    cpu_enable_sse();
    serial_write("OSML-READY\n");
    run();
    cpu_exit(0);
}
