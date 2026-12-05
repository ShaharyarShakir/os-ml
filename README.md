# OS overhead in machine learning inference

How much overhead does a conventional operating system add to ML inference, and
can bare metal reduce it? A 64-32-10 network runs as the same C code on native
Linux, in a Linux virtual machine and on a bare-metal kernel.

## Status

- **Built and tested:** training and export, the C engine, the Linux program,
  the bare-metal kernel, the Linux guest, the benchmark runner, statistics and
  plots. All environments produce bit-identical outputs, and the tests check
  them against PyTorch.
- **Results:** the final run is in `results/final-01` (30 rounds), and the
  write-up is [docs/report.md](docs/report.md). Folders named `results/trial-*`
  are rehearsals or interrupted runs. They are not results and are not committed.
- **What this can and cannot show:** "bare metal" here runs inside QEMU/KVM, so
  the host Linux still schedules it. The model is tiny (2,410 parameters) and
  fits in cache. See the threats to validity in `docs/experiment.md`.

## Requirements

x86_64 Linux with KVM (`/dev/kvm` readable) and Nix with flakes. Nix only sees
files tracked by Git, so in a fresh checkout run `git add -A` (or commit) before
`nix develop`. The trained model is committed in `artifacts/`, so no retraining
is needed.

## 1. Check that everything works (about 5 minutes)

```sh
nix develop
uv run pytest                                                   # 23 tests
uv run python -m analysis.run results/trial-smoke --runs 1 --no-energy
uv run python -m analysis.stats results/trial-smoke             # prints a summary
```

`pytest` compares C outputs with PyTorch and checks that both builds compile the
engine to the same instructions. The smoke run builds everything, boots both
guests once and runs native once. `trial-*` folders are ignored by Git.

## 2. Full measurement (about 20 minutes)

Plug in the charger and close other programs. These settings last until reboot:

```sh
# Energy counters (otherwise add --no-energy below)
sudo chmod a+r /sys/class/powercap/intel-rapl:0/energy_uj \
               /sys/class/powercap/intel-rapl:0:0/energy_uj
# Optional, less noise: fixed speed policy, and switch off the
# hyper-thread sibling of the measured CPU 2 (CPU 6 on the author's laptop)
echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor
echo 0 | sudo tee /sys/devices/system/cpu/cpu6/online
```

Then:

```sh
uv run python -m analysis.run results/NAME      # 30 rounds, random order
uv run python -m analysis.stats results/NAME    # writes results/NAME/summary.md
uv run python -m analysis.plots results/NAME    # writes results/NAME/plots/
uv run python -m analysis.disasm build/disasm   # compare the machine code
uv run python -m analysis.extra results/NAME    # post-hoc checks, extra.md
```

The runner warns if you are on battery or the machine is busy. Each results
folder keeps the raw per-pass timings, the machine details (`meta.json`), the
exact compiler commands (`*.ninja`) and an archive of the source code, so every
number in `summary.md` can be regenerated.

## Layout

| Path | Contents |
|---|---|
| `ml/`, `notebooks/` | Training and export (Python) |
| `engine/` | Shared C: forward pass, timer, benchmark loop, report |
| `linux/` | Linux program (native and guest) |
| `baremetal/` | Bare-metal kernel |
| `analysis/` | Images, runs, statistics, machine-code comparison |
| `docs/` | Report, experiment design, review guide |
| `results/` | Raw data and summaries |

`baremetal/include/limine.h` is the Limine protocol header; see
`baremetal/include/LICENSE.limine` (0BSD). The serial driver and linker script are adapted from the
author's `tiny-kernel` project.

## License

MIT, see `LICENSE`. The Limine header keeps its own 0BSD license.
