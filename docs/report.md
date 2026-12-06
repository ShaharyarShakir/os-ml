# How much does an operating system cost a small ML inference workload?

Shaharyar Shakir, 2026-12-06.

## Summary

I ran the same C inference code for a small neural network in three places:
native Linux, a Linux virtual machine, and a bare-metal kernel in an identical
virtual machine. Removing the guest operating system did not make a typical
forward pass faster (median 1,331 ns with Linux, 1,333 ns without). A long
fixed workload finished 1.8% sooner on bare metal, which also became ready in
about a fifth of the time after start (337 against 1,819 ms) and needed far less
memory. It also used 5.2% more processor energy per forward pass than the Linux
guest, which I cannot yet explain. All three produced bit-identical outputs. The
guest's longer fixed-workload time is associated with rare slow passes of several
microseconds; the experiment did not identify their cause. These results cover
one small model on one laptop, with "bare metal" meaning a guest on QEMU/KVM and not physical hardware.

## 1. Question

> How much overhead does a conventional operating system introduce when
> executing machine learning inference, and can a minimal bare-metal execution
> environment reduce that overhead?

My motivation for this project came from my interest in the intersection of
machine learning and computer systems. I wanted to understand what happens when
machine learning inference moves closer to the hardware, with fewer traditional
operating-system abstractions in the execution path. Operating systems provide
essential services such as process management, memory management and hardware
abstraction, and I was curious whether these services introduce measurable
overhead during inference, particularly for small models. A forward pass needs
none of them while it computes, so the question is whether their presence still
costs something.

Rather than assuming that removing the operating system would improve
performance, I tested the question experimentally, comparing native Linux, a Linux
virtual machine, and a bare-metal kernel running in an identical virtual
machine. "No difference" and "bare metal is slower" were accepted as possible
answers from the start. The goal was to understand not only whether an operating
system affects inference performance, but also where its overhead appears and
what trade-offs emerge when it is removed: in start-up time, memory and energy as
well as speed.

## 2. Hypotheses

These were written down in `docs/experiment.md` before the final run, after
short trial runs on a busy laptop that were used only to check the pipeline.
They are repeated here as written, not adjusted to the results.

1. **Typical latency.** The timed code makes no system calls, so the median
   forward pass of the Linux guest and bare metal will differ by little. "No
   measurable difference" is expected.
2. **Tail latency.** The Linux guest takes timer interrupts and has other tasks;
   bare metal has neither. The Linux guest is expected to show a higher 99th
   percentile.
3. **CPU use and energy.** Every environment will keep one CPU near 100% busy,
   with similar energy per forward pass. No strong expectation of a difference.
4. **Start-up and memory.** Bare metal will become ready sooner and use far
   less memory.

## 3. System

### 3.1 Model

A fully connected network with 64 inputs, 32 hidden units with ReLU, and 10
outputs: 2,410 `float32` parameters. It was trained in PyTorch on scikit-learn's
8x8 handwritten digits (1,437 training and 360 test images; Adam, learning rate
0.01, batch size 64, 100 epochs). It classifies 351 of the 360 test images
correctly (97.5%). The weights are exported to a 9,660-byte file, so the C code
does not depend on PyTorch.

### 3.2 Shared code

The forward pass, file parsers, timer, benchmark loops and report writer are one
set of C files in `engine/`. They use no C library, no dynamic allocation and no
file access. Both builds include these files directly and compile them with the
same optimisation flags (`-O2 -march=x86-64` and a shared list of others). A
disassembly check confirms that the engine, timer and measurement loops consist
of identical instructions in both programs. `-march=x86-64` limits the compiler
to the baseline instruction set, so AVX2 and FMA are not used.

### 3.3 Environments

| | A: native | B: Linux guest | C: bare metal |
|---|---|---|---|
| Machine | laptop | QEMU/KVM | QEMU/KVM |
| System | NixOS, Linux 6.18.57 | Linux 6.18.65 and busybox | the kernel in `baremetal/` |
| Program | static Linux binary | the same binary | freestanding kernel |
| Interrupts | on | on | off |
| Role | reference | comparison | comparison |

*QEMU* is a virtual machine program. *KVM* is the Linux feature that lets guest
instructions run directly on the real processor. B and C use the same QEMU
command (one virtual CPU, 256 MiB) and the same bootloader, Limine, from a CD
image. **B against C is the main comparison.**

```
            A: native              B: Linux guest            C: bare metal
        +----------------+     +--------------------+     +--------------------+
        | os-ml-linux    |     | os-ml-linux        |     | os-ml-kernel       |
        |  + engine/     |     |  + engine/         |     |  + engine/         |
        +----------------+     +--------------------+     +--------------------+
                               | Linux + busybox    |     | (no guest system)  |
                               +--------------------+     +--------------------+
                               | QEMU/KVM, 1 vCPU   |     | QEMU/KVM, 1 vCPU   |
        +------------------------------------------------------------------------+
        |              host: NixOS Linux, Intel i5-10310U, CPU 2                 |
        +------------------------------------------------------------------------+
```

### 3.4 What replaces the operating system

| Need | Linux | Bare metal |
|---|---|---|
| Load model and test data | read files | the bootloader places them in memory |
| Memory for buffers | `malloc` | fixed arrays |
| 64-bit mode and page tables | kernel | set up by Limine |
| Floating point (SSE) | already enabled | the kernel sets bits in CR0, CR4 and MXCSR |
| Output | `stdio` | a polled serial-port driver |
| Timing | time stamp counter | time stamp counter |
| Finishing | process exit | a QEMU exit device |

CR0 and CR4 are processor control registers that switch features on, and MXCSR
holds the floating-point settings. The bare-metal source in `baremetal/src/` is
about 250 lines of C and headers plus a 46-line linker script (the file that
places code and data in memory), excluding the Limine header. The compiled
kernel has 4,491 bytes of code.

Removing the operating system also removes things this workload did not need but
most applications do: scheduling, a file system, a heap, device drivers,
networking and protection between programs. The kernel installs no exception
handlers, so a fault resets the machine without a diagnostic.

## 4. Method

**Timing.** Each forward pass is timed with the *time stamp counter* (TSC), a
processor counter that advances at a constant 2.208 GHz on this machine. It
therefore measures time, not clock cycles, in steps of 0.45 ns. Memory fences
and compiler barriers keep the timed work between the two reads. The timer's own
cost (about 10 ns, measured with empty regions) is included and not subtracted.
Ticks are converted to time with the rate the native program measures against
the Linux clock. The bare-metal kernel has no clock to measure against, and the
rate measured inside the Linux guest was identical to 7 digits.

**One run.** 200,000 untimed passes so that each environment starts after the
same stretch of work; 10,000 timed empty regions; 1,000 warm-up passes and
10,000 timed passes cycling through the 360 test inputs; an output check; then
2,000,000 passes back to back (the *fixed workload*).

**Experiment.** 30 rounds. Each round starts one native process and boots each
guest once, in random order (seed 0).

**Measured from outside.** For the fixed workload the host records the CPU time
of the process or virtual machine, and the processor's energy counters (*RAPL*).
These counters cover the whole processor chip, not one program. Boot time is
measured from starting QEMU to the guest's "ready" line.

**Statistics.** Timings within a run are not independent, so each run is
summarised first and environments are compared using 30 per-run values. I report
the difference of medians, a 95% bootstrap interval (10,000 resamples) and a
permutation-test p value; with 10,000 permutations the smallest possible p is
about 0.0001, reported here as p < 0.001. Nothing is filtered out. Up to 15
comparisons were made, so a few small p values could arise by chance. The comparisons named in
advance were median and 99th-percentile latency, bare metal against the Linux
guest.

**Conditions.** ThinkPad L13 Gen 1, Intel i5-10310U, mains power, `performance`
CPU speed policy, turbo on. QEMU and the native program were pinned to CPU 2,
and CPU 6, which shares its physical core, was switched off. GCC 16.2.0,
QEMU 11.1.2, Limine 12.11.2, Crux 0.2.4 (the build tool).

## 5. Results

All numbers come from `results/final-01/summary.md` unless stated otherwise.
Each cell is the median of 30 runs, with the lowest and highest run in brackets.

### 5.1 Output consistency

All three environments produced the same hash of all output bytes
(1153929475) and the same floating-point settings. No prediction differed from
PyTorch's, and the largest output difference from PyTorch was 7.63e-06.

### 5.2 Latency

| Forward pass (ns) | Native | Linux guest | Bare metal |
|---|---|---|---|
| Median | 1328 [1327, 1333] | 1331 [1301, 1339] | 1333 [1332, 1340] |
| 90th percentile | 1346 [1345, 1435] | 1351 [1319, 1533] | 1357 [1354, 1430] |
| 99th percentile | 1364 [1361, 1743] | 1373 [1339, 3085] | 1378 [1374, 1861] |
| Maximum (µs) | 8.6 [2.7, 66] | 22 [16, 192] | 20 [4.2, 148] |

![Median and 99th percentile latency per run](../results/final-01/plots/latency.png)

| Bare metal minus Linux guest | Difference | 95% interval | p |
|---|---|---|---|
| Median forward pass | +2.7 ns (+0.2%) | [+2.3, +2.7] ns | 0.002 |
| 99th percentile | +5.0 ns (+0.4%) | [-55.7, +12.2] ns | 0.29 |
| Fixed workload time | -0.049 s (-1.8%) | [-0.051, -0.047] s | < 0.001 |

![Share of passes slower than a given time](../results/final-01/plots/latency_distribution.png)

The figure above pools every pass and is shown for shape only.

### 5.3 Fixed workload, CPU use and energy

| 2,000,000 passes | Native | Linux guest | Bare metal |
|---|---|---|---|
| Time (s) | 2.626 [2.621, 2.759] | 2.697 [2.681, 2.759] | 2.648 [2.642, 2.665] |
| CPU use (%) | 99.9 | 99.5 | 99.8 |
| Package power (W) | 14.7 [13.8, 22.2] | 14.9 [13.2, 16.4] | 15.9 [14.7, 16.8] |
| Package energy per pass (µJ) | 19.3 [18.2, 30.6] | 20.0 [17.8, 22.6] | 21.1 [19.5, 22.3] |

Bare metal used 1.04 µJ (5.2%) more per pass than the Linux guest
(95% interval [0.66, 1.29] µJ, p < 0.001). Idle power is not subtracted.

![Energy per forward pass and power](../results/final-01/plots/energy.png)

### 5.4 Start-up, loading and memory

| | Native | Linux guest | Bare metal |
|---|---|---|---|
| Boot to ready (ms) | not measured | 1819 [1792, 1945] | 337 [314, 353] |
| Parse model (µs) | 0.087 | 0.106 | 0.49 |
| Read and parse model (µs) | 18.6 | 17.1 | not comparable |
| Peak resident memory of program (KiB) | 1160 | 1120 | not measured |

![Boot time](../results/final-01/plots/boot_time.png)

Memory was measured differently in the two guests, so these figures show the
scale of the difference and are not a precise ratio.

- **Linux guest:** 41,108 KiB in use before the benchmark
  (`MemTotal - MemAvailable`). Its kernel image is 13.9 MB and its compressed
  start-up file system 1.3 MB.
- **Bare metal:** 166,683 bytes of kernel code and data, of which 160,000 are
  timing results. With the model and test files this is about 278 KiB. The
  stack and the bootloader's page tables are not counted.

## 6. Discussion

**Hypothesis 1, typical latency: supported in size, not in the strict sense.**
The difference in medians is 2.7 ns, six steps of the counter, out of about
1,330 ns. I expected no measurable difference, but this one is statistically
detectable (p = 0.002). It is smaller than the spread between runs of the Linux
guest (1,301 to 1,339 ns), and its sign favours Linux. I consider it of no
practical importance.
A likely reason for so small a difference is that the timed code is pure computation on data that fits in
cache, run directly by the processor in both guests. The fastest guest run
(1,301 ns) was the very first one, and in that run the host reported a slightly
higher clock speed (4.4 instead of 4.3 GHz). The speed was sampled only once per
run, at the end of the fixed workload and after the latency timing, so this is a
hint, not an explanation.

**Hypothesis 2, tail latency: not supported at the 99th percentile.** No
difference was detected. The interval reaches -56 ns, so a modest advantage for
bare metal is not ruled out.

The fixed workload nevertheless took 1.8% longer in the Linux guest, about 24 ns
per pass. The medians cannot show this, but the means can: 1,369 ns per timed
pass in the guest against 1,341 ns on bare metal, a gap of 28 ns. That gap lies
in rare slow passes beyond the 99th percentile. In a typical guest run, passes
slower than 2 µs add 37 ns to the average pass, against 6 ns on bare metal. The
difference, about 31 ns, is as large as the whole gap in means. The guest also
had about 2,600 passes slower than 5 µs per second of timed work, against about 150 on bare metal.
These figures are in `results/final-01/extra.md`, and this analysis was not
planned in advance.

The post-hoc analysis associates the guest's longer fixed-workload time with
occasional passes several microseconds slower than the run median, rather than
with a shift in typical latency. Timer interrupts or other guest-kernel activity
are plausible causes; under virtualisation, handling an event may also involve
a switch to the host and back (a *VM exit*). I did not trace individual slow
passes, so this is an explanation to test, not an identified cause.

Bare metal also had slow passes with its interrupts off: the slowest pass in a
typical run took about 20 µs. The host can still interrupt a virtual machine,
which may account for these.

**Hypothesis 3, CPU use and energy: partly supported.** CPU use was close to
100% everywhere. Energy was not similar: bare metal used more than the Linux
guest despite finishing sooner. One possibility is that something in the
bare-metal setup keeps the processor in a higher power state, but I have no
measurement that tests this. Because the counters include the host and every
other program, the difference should not be read as the energy cost of either
guest alone.

**Hypothesis 4, start-up and memory: supported, with limits.** Bare metal booted
about 5.4 times faster, and the ranges do not overlap, although no formal test was
run. It includes firmware, bootloader and image loading, and the two images
differ greatly in size (16.0 MB against 0.9 MB). The memory difference is large
under either way of counting.

Parsing was slower on bare metal. It is one measurement per run of code
executing for the first time, with cold caches, so I do not attribute it to the
presence or absence of an operating system.

**Answer to the question.** For this workload, the operating system added little
to the inference computation: nothing of practical size to a typical pass, and
about 2% to sustained throughput when comparing the two guests. Its larger costs
were in start-up time and memory. Whether that justifies a bare-metal system
depends on whether start-up and memory matter for the application, set against
everything the operating system provides.

**A robustness check.** Idle power before rounds 3, 8, 13, 18, 23 and 28 was
about 6.5 W instead of about 2.5 W, so something else was periodically active.
Repeating the comparisons without those rounds (decided after seeing the data,
`results/final-01/extra.md`) left the conclusions for bare metal against the
Linux guest unchanged. One secondary comparison, median latency of bare metal against
native, moved from p = 0.056 to p = 0.016, so I draw no conclusion from it.

## 7. Threats to validity

- **One machine, one small model.** The 2,410 parameters fit in cache. The
  results say nothing about models limited by memory bandwidth, or about AVX
  code.
- **Virtualised bare metal.** The host Linux still schedules and interrupts the
  virtual CPU. This compares one guest system with another, not hardware with an
  operating system.
- **Shared host CPU.** QEMU's own threads run on the same CPU as the virtual
  CPU, and the rest of the desktop system was still running.
- **Not a minimal Linux.** B uses a general-purpose distribution kernel. A
  stripped-down kernel might narrow the start-up and memory gaps.
- **More than one thing differs between B and C**, including page sizes,
  interrupt setup and Linux's security mitigations. The experiment cannot say
  which of them causes a given difference.
- **Energy** readings cover the whole processor chip and were taken with turbo
  on.
- **Marker timing.** The host sees the start and end of the fixed workload
  through a pipe, which adds an error of a few milliseconds to host-side CPU
  time and energy.
- **A single session.** All 30 rounds ran on one day, in one boot of the host,
  with one random order (seed 0).
- **Borrowed time base.** Bare metal converts ticks to time with the rate the
  native program measured. All environments read the same hardware counter, so
  this affects absolute times equally, not the comparisons.
- **Analyses after the fact.** The mean latencies, the slow-pass figures and the
  check without busy rounds were chosen after seeing the data. They support the
  interpretation but were not tested as hypotheses.

## 8. Next steps

1. Run on physical hardware without a host operating system.
2. Use a larger model that does not fit in cache.
3. Build a minimal Linux kernel, to separate "Linux" from "this distribution's
   Linux".
4. Count interrupts and trace slow passes, to test the explanation for the
   1.8% difference.
5. Investigate the energy result, for example by recording processor frequency
   and power states throughout the workload.

## Reproducing

See `README.md`. In short, inside `nix develop`:

```sh
uv run pytest
uv run python -m analysis.run results/NAME
uv run python -m analysis.stats results/NAME
uv run python -m analysis.plots results/NAME
uv run python -m analysis.extra results/NAME
```

`results/final-01` holds the raw timings, machine details, compiler commands and
an archive of the source that produced them. `analysis/extra.py` was written
after the run, so it is not in that archive.
