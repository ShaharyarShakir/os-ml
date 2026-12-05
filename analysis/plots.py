"""Draw figures from the raw files of one experiment.

    uv run python -m analysis.plots results/NAME     # writes results/NAME/plots/

The tables behind the figures are in summary.md (analysis.stats). Each
environment always has the same colour.
"""

import argparse
import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw to files, no window

import matplotlib.pyplot as plt
import numpy as np

from analysis import stats

# Three colours that stay distinct with the common forms of colour blindness.
COLOURS = {"native": "#257de0", "guest": "#f47230", "bare": "#00b894"}
LABELS = {"native": "native Linux", "guest": "Linux guest", "bare": "bare metal"}
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK,
    "axes.spines.top": False, "axes.spines.right": False,
    "figure.dpi": 100, "savefig.dpi": 200,
})


def label(number: float) -> str:
    return f"{number:,.0f}" if abs(number) >= 100 else f"{number:.3g}"


def strip(axis, values: dict, key: str, title: str, unit: str) -> None:
    """One dot per run, a line at the median of the runs, and its value."""
    names = [n for n in values if key in values[n][0]]
    rng = np.random.default_rng(0)  # sideways jitter only, to separate dots
    for position, name in enumerate(names):
        column = np.array([run[key] for run in values[name]])
        x = position + rng.uniform(-0.12, 0.12, len(column))
        axis.scatter(x, column, s=22, color=COLOURS[name], edgecolor="white",
                     linewidth=0.6, zorder=3)
        median = np.median(column)
        axis.hlines(median, position - 0.25, position + 0.25, color=INK,
                    linewidth=1.5, zorder=4)
        axis.annotate(label(median), (position + 0.27, median), va="center")
    axis.set_xticks(range(len(names)), [LABELS[n] for n in names])
    axis.set_xlim(-0.5, len(names) - 0.4)
    axis.set_title(title, loc="left")
    axis.set_ylabel(unit)
    axis.grid(axis="y", color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)
    axis.set_ylim(bottom=0)  # lengths from zero, so differences are not inflated


def save(figure, directory: Path, name: str, note: str) -> None:
    figure.text(0.01, 0.005, note, color=MUTED, fontsize=7)
    figure.tight_layout(rect=(0, 0.04, 1, 1))
    figure.savefig(directory / name)
    plt.close(figure)


def strips(values, panels, directory, name, note) -> None:
    """Side by side strip charts, each with its own axis."""
    panels = [p for p in panels if any(p[0] in v[0] for v in values.values())]
    if not panels:
        return
    figure, axes = plt.subplots(1, len(panels), figsize=(4 * len(panels), 3.4),
                                squeeze=False)
    for axis, panel in zip(axes[0], panels):
        strip(axis, values, *panel)
    save(figure, directory, name, note)


def distribution(raw, tsc_hz: float, directory: Path) -> None:
    """Share of all forward passes slower than a given time."""
    figure, axis = plt.subplots(figsize=(7, 3.8))
    for name, runs in raw.items():
        ns = np.sort(np.concatenate([t["forward"] for _, t in runs])) * 1e9 / tsc_hz
        share = 1 - np.arange(len(ns)) / len(ns)
        axis.plot(ns / 1000, share, color=COLOURS[name], linewidth=2,
                  label=LABELS[name])
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.set_xlabel("time of one forward pass (µs, log scale)")
    axis.set_ylabel("share of passes at least this slow (log)")
    axis.set_title("Distribution of single-pass latency", loc="left")
    axis.grid(color=GRID, linewidth=0.8)
    axis.legend(frameon=False)
    save(figure, directory, "latency_distribution.png",
         "All passes of all runs pooled, for shape only. Comparisons use per-run values.")


def memory(directory: Path, output: Path) -> None:
    """Memory in each guest. The two numbers are measured differently."""
    used = []
    for log in sorted(directory.glob("guest_*.log")):
        found = dict(re.findall(r"(Mem\w+):\s+(\d+) kB", log.read_text()))
        if found:
            used.append(int(found["MemTotal"]) - int(found["MemAvailable"]))
    meta_path = directory / "meta.json"
    if not used or not meta_path.exists():
        return
    meta = json.loads(meta_path.read_text())
    # "size" prints a header line, then text, data, bss, total, ...
    text, data, bss = (int(x) for x in meta["kernel_sections"].split("\n")[1].split()[:3])
    inputs = meta["sizes_bytes"]["model"] + meta["sizes_bytes"]["testset"]

    names = ["guest", "bare"]
    kib = [np.median(used), (text + data + bss + inputs) / 1024]
    figure, axis = plt.subplots(figsize=(7, 2.4))
    axis.barh([LABELS[n] for n in names], kib, color=[COLOURS[n] for n in names],
              height=0.6)
    for position, value in enumerate(kib):
        axis.annotate(f" {value:,.0f} KiB", (value, position), va="center")
    axis.invert_yaxis()
    axis.set_xlim(0, max(kib) * 1.18)
    axis.set_xlabel("KiB")
    axis.set_title("Memory in use (measured differently, see note)", loc="left")
    save(figure, output, "memory.png",
         "Guest: MemTotal - MemAvailable before the benchmark. Bare metal: kernel "
         "sections plus both input files;\nexcludes the stack and bootloader page "
         "tables, includes 156 KiB of timing results.")


def plot(directory: Path) -> Path:
    raw, tsc_hz = stats.load_runs(directory)
    values = stats.all_values(directory, raw, tsc_hz)
    output = directory / "plots"
    output.mkdir(exist_ok=True)
    runs = min(len(v) for v in values.values())
    note = f"One dot per run ({runs} per environment); line and number: median of runs."

    strips(values, [("forward_median_ns", "Typical latency (median)", "ns"),
                    ("forward_p99_ns", "Tail latency (99th percentile)", "ns")],
           output, "latency.png", note)
    distribution(raw, tsc_hz, output)
    strips(values, [("boot_ms", "Boot: QEMU start to program ready", "ms")],
           output, "boot_time.png", note)
    strips(values, [("cpu_utilisation_percent", "CPU use during fixed workload", "%"),
                    ("loop_s_host", "Time for the fixed workload", "s")],
           output, "cpu.png", note + "\nCPU use: process or virtual machine CPU time "
           "over elapsed time, seen from the host.")
    strips(values, [("package_energy_per_inference_uj", "Energy per forward pass", "µJ"),
                    ("package_power_w", "Processor power during workload", "W")],
           output, "energy.png", note + "\nWhole processor chip (RAPL), including "
           "everything else running. Idle power is not subtracted.")
    memory(directory, output)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(f"figures in {plot(args.directory)}")


if __name__ == "__main__":
    main()
