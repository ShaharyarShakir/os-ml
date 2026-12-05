# Review guide

Read in this order. For each part, answer the questions without looking.

## 1. Bare-metal boot (`baremetal/`)

- `src/main.c:120` `kmain`: the first C code to run after the bootloader. It sets
  up the serial port, enables floating point, runs, then exits QEMU.
- `src/cpu.c:20` `cpu_enable_sse`: sets bits in CR0 and CR4 (*control
  registers*, which switch processor features on and off) and loads MXCSR (the
  floating-point settings register).
- `src/main.c:65` `run`: finds the two files Limine loaded (*modules*), parses
  them, times, checks, prints.
- `src/serial.c`: writes bytes to the serial chip through *I/O ports* (a separate
  address space for devices), waiting until the chip is ready.
- `linker.ld`: where code and data sit in memory.

Questions: Why would a `float` addition before `cpu_enable_sse` reset the
machine? Why is `kmain` compiled without SSE? Where does the weight data come
from without a file system? What do `-ffreestanding` and `-nostdlib` remove?

## 2. Shared measurement code (`engine/`)

- `bench.c:10` `bench_forward`, the timed loop; `bench.c:27` `bench_empty`.
- `bench.c:38` `bench_check`: output check with a *hash* (a short fingerprint of
  all output bytes).
- `bench.c:73` `bench_loop`: the fixed workload, also used as warm-up.
- `report.c`: formats numbers by hand, because there is no `printf`.

Questions: Why warm-up passes? Why record every pass? Why must both builds use
this same code? Why does `bench_loop` need a compiler barrier?

## 3. Linux side

- `linux/src/bench_main.c:96` the `bench` command; line 55 peak memory.
- `linux/crux.toml` and `baremetal/crux.toml`: compare the flags.

Questions: Why is the program *static* (all libraries inside the file)? Why do
the arrays get written before timing?

## 4. Experiment (`analysis/`)

- `images.py:36` the guest's first program; `:53` and `:62` bootloader
  settings; `:149` the virtual machine; `:168` boot and capture.
- `run.py:205` random order per round.
- `monitor.py`: CPU time and energy read at the two marker lines.
- `stats.py:108` bootstrap interval and permutation test.
- `disasm.py:21` machine-code comparison; `plots.py` draws the figures.

Questions: Why a fixed amount of work rather than a fixed duration? Why can the
energy figure not be blamed on the guest alone? Why compare per-run medians
instead of pooling 300,000 timings? What does a p value say, and not say? Why
does identical machine code not make the two environments identical?
