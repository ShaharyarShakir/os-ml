/*
 * Empty stand-in. GCC's intrinsics headers include <mm_malloc.h>, which needs
 * <stdlib.h> from a C library. The kernel has none and never allocates, and
 * this directory is searched before the compiler's own headers.
 */
