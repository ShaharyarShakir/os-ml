/* Functions shared by the Linux source files. */
#ifndef OS_ML_LINUX_H
#define OS_ML_LINUX_H

#include <stddef.h>

/* Read a whole file into memory from malloc. Returns NULL on failure. */
void *read_file(const char *path, size_t *size);

/* The "bench" command. argv[0] is "bench". Returns the exit status. */
int bench_main(int argc, char **argv);

#endif
