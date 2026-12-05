# Experiment: operating system overhead on a small inference workload

Written before the final run. A 3-run trial (`results/trial-03`) was seen first,
on a busy laptop; it was used to check that the pipeline works.

## Hypotheses

1. **Typical latency.** The timed region is pure computation with no system
   calls, so the median forward pass of the Linux guest (B) and bare metal (C)
   will differ by little. "No measurable difference" is expected.
2. **Tail latency.** B takes timer interrupts and has other tasks; C has neither.
   B is expected to show a higher 99th percentile.
3. **CPU use and energy.** During a fixed workload both guests keep one CPU busy,
   so CPU use should be near 100% in all environments and energy per forward pass
   similar. No strong expectation of a difference.
4. **Start-up and memory.** C is expected to become ready sooner and use far
   less memory than B.

## Environments

| | A: native | B: Linux guest | C: bare metal |
|---|---|---|---|
| Machine | the laptop | QEMU/KVM | QEMU/KVM, same command |
| Boot | already running | BIOS, Limine, CD image | BIOS, Limine, CD image |
| System | NixOS | stock Nix kernel, busybox | `baremetal/` only |
| Program | static `os-ml-linux` | the same file | `os-ml-kernel` |
| Interrupts | on | on | off |
| Page tables | Linux | Linux | set up by Limine |

Both guests: 1 vCPU (`-cpu host,migratable=no`), 256 MiB, QEMU pinned to host
CPU 2. The exact command is saved in each `meta.json`.

## Procedure

```sh
nix develop
uv run pytest                                   # outputs and machine code
uv run python -m analysis.run results/final-01  # 30 rounds
uv run python -m analysis.stats results/final-01
```

Before any timing, every run does the same 200,000 passes, so that each starts
after the same stretch of work.

Each round starts one native process and boots both guests, in a random order
(seed 0). Each run does 1,000 untimed warm-up passes and 10,000 timed passes,
cycling through the 360 test inputs, and 10,000 empty regions to show the cost of
the timer. Before the run: mains power connected, other programs closed.

**Fixed workload.** Each run then does 2,000,000 forward passes between two
marker lines. At each marker the host reads the CPU time of the process or
virtual machine and the processor's energy counters (*RAPL*). Idle power is
sampled for 5 s before each round. The measuring script itself runs on other CPU
cores. Each results folder keeps an archive of the exact source code.

Energy counters are readable only by root. This lasts until a reboot:

```sh
sudo chmod a+r /sys/class/powercap/intel-rapl:0/energy_uj \
               /sys/class/powercap/intel-rapl:0:0/energy_uj
```

Recommended, to reduce disturbance (also undone by a reboot): hold the speed
policy at `performance`, and switch off CPU 6, which shares a physical core with
the measured CPU 2.

```sh
echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor
echo 0 | sudo tee /sys/devices/system/cpu/cpu6/online
```

## Analysis

Each run is summarised on its own (median, percentiles); environments are
compared using the 30 per-run values: difference of medians, 95% bootstrap
interval and a permutation test. No outliers are removed and timer cost is not
subtracted. Each of the three pairs of environments is compared on up to five
values, so up to 15 comparisons are made and some p values below 0.05 can be
expected by chance. The main comparisons, named in advance, are bare metal
against the Linux guest for median and 99th percentile latency.

## Checks

- Every environment must report the same output hash (bit-identical outputs).
- `python -m analysis.disasm` must report identical instructions for the engine,
  timer and measurement loop. It compares instructions, not the data they load.

## Threats to validity

- **One machine, one small model.** 2,410 parameters fit in the CPU's cache, so
  the result says nothing about models limited by memory.
- **Virtualised "bare metal".** C runs on QEMU/KVM, so the host Linux still
  schedules the vCPU and can interrupt it. The comparison is guest system
  against guest system, not against real hardware.
- **Shared CPU.** CPU 2 shares a physical core with CPU 6, and QEMU's own threads
  are pinned to CPU 2 along with the vCPU.
- **Speed changes.** Turbo is on, and the governor (Linux's speed policy) is
  recorded in `meta.json`. The time stamp counter measures time, not cycles.
  Trials showed run-to-run differences of about 2x on a busy machine.
- **Energy** covers the whole processor chip, including the host system and any
  other program. It is not the energy of the guest alone.
- **Markers** reach the host through a pipe, so the measured window has an error
  of a few milliseconds in a few seconds.
- **Parse time** is one measurement per run of code running for the first time,
  so caches and page mappings are cold and differ between environments.
- **Not a minimal Linux.** B uses a general-purpose distribution kernel.
- **Other differences between B and C** besides "an operating system": page
  sizes, interrupt setup, Linux's security mitigations.
- **Boot time** includes firmware and bootloader, and depends on image size.
- **Load time is not comparable:** Linux reads a file; on bare metal the
  bootloader has already placed it in memory. Only parse time exists in both.
- **CPU use** is seen from the host. It does not show how the guest divides its
  own time.
