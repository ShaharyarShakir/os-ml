/*
 * Writes the raw report: "# key: value" lines, then a CSV table of TSC ticks.
 * No libc, so numbers are formatted by hand. #included by bench.c.
 */

static void emit_u64(emit_fn emit, void *context, uint64_t value)
{
    char text[21]; /* 20 digits and the terminating zero */
    char *p = text + sizeof text - 1;

    *p = '\0';
    do {
        *--p = (char)('0' + value % 10);
        value /= 10;
    } while (value != 0);
    emit(context, p);
}

void report_value(emit_fn emit, void *context, const char *key,
                  uint64_t value)
{
    emit(context, "# ");
    emit(context, key);
    emit(context, ": ");
    emit_u64(emit, context, value);
    emit(context, "\n");
}

void report_check(emit_fn emit, void *context, const struct check *check)
{
    /* In billionths, to avoid formatting floating point. NaN becomes huge. */
    uint64_t diff_e9 = check->max_diff < 1.0e6f
                           ? (uint64_t)(check->max_diff * 1.0e9f)
                           : UINT32_MAX;

    report_value(emit, context, "correct", check->correct);
    report_value(emit, context, "disagree", check->disagree);
    report_value(emit, context, "output_hash", check->output_hash);
    report_value(emit, context, "max_diff_e9", diff_e9);
}

void report_columns(emit_fn emit, void *context)
{
    emit(context, "kind,index,ticks\n");
}

void report_ticks(emit_fn emit, void *context, const char *kind,
                  const uint64_t *ticks, size_t n)
{
    for (size_t i = 0; i < n; i++) {
        emit(context, kind);
        emit(context, ",");
        emit_u64(emit, context, i);
        emit(context, ",");
        emit_u64(emit, context, ticks[i]);
        emit(context, "\n");
    }
}
