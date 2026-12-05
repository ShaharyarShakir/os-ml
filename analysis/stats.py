"""Statistics computed from the raw files written by analysis.run.

    uv run python -m analysis.stats results/NAME

Timings within one run are not independent of each other, so each run is
summarised on its own and environments are compared using those summaries.
Nothing is removed: no outlier filtering, no subtraction of timer cost.
Prints a report and saves it as summary.md next to the data.
"""

import argparse
import json
import re
from pathlib import Path

import numpy as np

ENVIRONMENTS = ("native", "guest", "bare")
RESAMPLES = 10000


def parse_report(text: str):
    """Return (header values, {kind: ticks array}) for one raw report."""
    header, ticks = {}, {}
    lines = iter(text.splitlines())
    for line in lines:
        if not line.startswith("# "):
            break  # the column names
        key, value = line[2:].split(":", 1)
        header[key] = int(value)
    for line in lines:
        kind, _, value = line.split(",")
        ticks.setdefault(kind, []).append(int(value))

    for kind in ("empty", "forward"):
        if len(ticks.get(kind, [])) != header["samples"]:
            raise ValueError(f"wrong number of '{kind}' rows")
    return header, {kind: np.array(v) for kind, v in ticks.items()}


def read_run(path: Path):
    return parse_report(path.read_text())


def summarise(values) -> dict:
    p25, median, p75, p90, p99 = np.percentile(values, [25, 50, 75, 90, 99])
    return {
        "min": float(np.min(values)),
        "median": float(median),
        "iqr": float(p75 - p25),  # width of the middle half
        "p90": float(p90),
        "p99": float(p99),
        "max": float(np.max(values)),
    }


def host_values(directory: Path) -> dict:
    """{(environment, round): {column: number}} from runs.csv."""
    path = directory / "runs.csv"
    if not path.exists():
        return {}
    lines = path.read_text().splitlines()
    columns = lines[0].split(",")[2:]
    result = {}
    for line in lines[1:]:
        name, number, *cells = line.split(",")
        result[name, int(number)] = {
            c: float(v) for c, v in zip(columns, cells) if v
        }
    return result


def loop_values(header, host, tsc_hz: float) -> dict:
    """The fixed workload: speed seen inside, CPU use and energy seen outside."""
    passes = header["loop_passes"]
    values = {"loop_s_inside": header["loop_ticks"] / tsc_hz}
    if "wall_s" in host:
        values["loop_s_host"] = host["wall_s"]
        values["cpu_utilisation_percent"] = 100 * host["cpu_s"] / host["wall_s"]
    for domain in ("package", "core"):
        if f"{domain}_j" in host:
            joules = host[f"{domain}_j"]
            values[f"{domain}_power_w"] = joules / host["wall_s"]
            values[f"{domain}_energy_per_inference_uj"] = joules / passes * 1e6
    if "cpu_mhz" in host:
        values["cpu_mhz"] = host["cpu_mhz"]
    if "boot_ms" in host:
        values["boot_ms"] = host["boot_ms"]
    return values


def run_values(header, ticks, tsc_hz: float) -> dict:
    """One run's results, converted from ticks to time."""
    ns = 1e9 / tsc_hz
    values = {}
    for kind in ("forward", "empty"):
        for name, value in summarise(ticks[kind] * ns).items():
            values[f"{kind}_{name}_ns"] = value
    for key in ("parse", "load"):
        if f"{key}_ticks" in header:
            values[f"{key}_us"] = header[f"{key}_ticks"] * ns / 1000
    if "peak_rss_kib" in header:
        values["peak_rss_kib"] = header["peak_rss_kib"]
        values["migrated"] = float(header["cpu_before"] != header["cpu_after"])
    return values


def compare(a, b, seed: int = 0) -> dict:
    """How different are two sets of per-run values?

    difference: median(b) - median(a).
    low, high: 95% bootstrap interval, from resampling the runs with
    replacement and recomputing the difference.
    p: permutation test, the share of random relabellings of the runs that give
    a difference at least as large as the observed one.
    """
    a, b = np.asarray(a, float), np.asarray(b, float)
    rng = np.random.default_rng(seed)
    observed = np.median(b) - np.median(a)

    boot = np.median(rng.choice(b, (RESAMPLES, len(b))), axis=1) - np.median(
        rng.choice(a, (RESAMPLES, len(a))), axis=1
    )
    pooled = np.concatenate([a, b])
    shuffled = rng.permuted(np.tile(pooled, (RESAMPLES, 1)), axis=1)
    relabelled = np.median(shuffled[:, len(a):], axis=1) - np.median(
        shuffled[:, : len(a)], axis=1
    )
    extreme = np.sum(np.abs(relabelled) >= abs(observed))
    low, high = np.percentile(boot, [2.5, 97.5])
    return {
        "difference": float(observed),
        "percent": float(100 * observed / np.median(a)),
        "low": float(low),
        "high": float(high),
        "p": float((extreme + 1) / (RESAMPLES + 1)),
    }


def table(columns, rows) -> list[str]:
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return lines


def conditions_and_memory(directory: Path) -> list[str]:
    """Sections taken from the files saved around the timings."""
    out = []
    conditions = directory / "conditions.csv"
    if conditions.exists():
        rows = [l.split(",") for l in conditions.read_text().splitlines()[1:]]
        load = [float(r[1]) for r in rows]
        power = ", ".join(sorted({r[2] for r in rows}))
        idle = [float(r[4]) for r in rows if len(r) > 4 and r[4]]
        out += ["", "## Conditions"]
        if idle:
            out += ["", f"Idle processor power before each round: median "
                        f"{np.median(idle):.3g} W, range {min(idle):.3g} to "
                        f"{max(idle):.3g} W."]
        out += ["",
                f"Host load average at the start of each round: median "
                f"{np.median(load):.2f}, highest {max(load):.2f}. "
                f"On mains power: {power}."]

    used = []
    for log in sorted(directory.glob("guest_*.log")):
        memory = dict(re.findall(r"(Mem\w+):\s+(\d+) kB", log.read_text()))
        if memory:
            used.append(int(memory["MemTotal"]) - int(memory["MemAvailable"]))
    meta = directory / "meta.json"
    if used and meta.exists():
        meta = json.loads(meta.read_text())
        sizes = meta["sizes_bytes"]
        out += ["", "## Memory and size", "",
                f"- Linux guest, memory in use before the benchmark "
                f"(MemTotal - MemAvailable): median {np.median(used):.0f} KiB",
                f"- Linux guest kernel image: {sizes['guest_kernel']} bytes; "
                f"startup file system (compressed): {sizes['initramfs']} bytes",
                f"- Bare-metal kernel file: {sizes['kernel']} bytes",
                f"- Model file: {sizes['model']} bytes; test file: {sizes['testset']} bytes",
                "", "Bare-metal kernel sections in memory (bytes). The bss column "
                "includes 160,000 bytes of timing results:", "",
                "```", meta["kernel_sections"], "```"]
    return out


def run_files(directory: Path, name: str) -> list[Path]:
    """Raw files of one environment, in round order (name_007.csv is round 7)."""
    return sorted(directory.glob(f"{name}_[0-9][0-9][0-9].csv"))


def round_of(path: Path) -> int:
    return int(path.stem.rsplit("_", 1)[1])


def load_runs(directory: Path):
    """Return ({environment: [(header, ticks)]}, the common TSC rate)."""
    raw = {
        name: [read_run(p) for p in run_files(directory, name)]
        for name in ENVIRONMENTS
    }
    raw = {name: runs for name, runs in raw.items() if runs}
    if "native" not in raw:
        raise SystemExit(f"no native runs in {directory}")
    # One tick rate for every environment: all read the same hardware counter.
    return raw, float(np.median([h["tsc_hz"] for h, _ in raw["native"]]))


def all_values(directory: Path, raw, tsc_hz: float) -> dict:
    """{environment: [one dict of results per run]}."""
    host = host_values(directory)
    values = {}
    for name, runs in raw.items():
        values[name] = []
        rounds = [round_of(p) for p in run_files(directory, name)]
        for number, (header, ticks) in zip(rounds, runs):
            value = run_values(header, ticks, tsc_hz)
            if "loop_ticks" in header:
                value |= loop_values(header, host.get((name, number), {}), tsc_hz)
            values[name].append(value)
    return values


def report(directory: Path) -> str:
    raw, tsc_hz = load_runs(directory)
    values = all_values(directory, raw, tsc_hz)

    out = [f"# Results: {directory.name}", ""]
    out += [f"TSC rate used for all environments: {tsc_hz / 1e9:.6f} GHz"]
    if "guest" in raw:
        guest_hz = float(np.median([h["tsc_hz"] for h, _ in raw["guest"]]))
        out += [f"TSC rate measured inside the Linux guest: {guest_hz / 1e9:.6f} GHz"]

    out += ["", "## Per-run values: median across runs [lowest, highest]", ""]
    names = list(dict.fromkeys(k for v in values.values() for k in v[0]))
    rows = []
    for key in names:
        row = [key]
        for runs in values.values():
            if key not in runs[0]:
                row.append("not measured")
                continue
            column = np.array([r[key] for r in runs])
            row.append(f"{np.median(column):.4g} [{column.min():.4g}, {column.max():.4g}]")
        rows.append(row)
    rows.append(["runs"] + [len(runs) for runs in values.values()])
    out += table(["value"] + list(values), rows)

    out += ["", "## Differences (second minus first)", ""]
    rows = []
    for first, second in (("guest", "bare"), ("native", "guest"), ("native", "bare")):
        if first not in values or second not in values:
            continue
        for key in ("forward_median_ns", "forward_p99_ns", "loop_s_inside",
                    "cpu_utilisation_percent", "package_energy_per_inference_uj"):
            if key not in values[first][0] or key not in values[second][0]:
                continue
            c = compare([r[key] for r in values[first]],
                        [r[key] for r in values[second]])
            rows.append([
                f"{second} - {first}", key, f"{c['difference']:+.4g}",
                f"{c['percent']:+.1f}%", f"[{c['low']:+.4g}, {c['high']:+.4g}]",
                f"{c['p']:.4f}",
            ])
    out += table(["pair", "value", "difference (units of value)", "relative", "95% interval", "p"], rows)

    out += ["", "## Output consistency", ""]
    rows = []
    for name, runs in raw.items():
        def seen(key):
            return ", ".join(str(v) for v in sorted({h[key] for h, _ in runs}))
        masked = sorted({hex(h["mxcsr"] & ~0x3F) for h, _ in runs})  # ignore flags
        rows.append([name, seen("output_hash"), seen("correct"), seen("disagree"),
                     seen("max_diff_e9"), ", ".join(masked)])
    out += table(["environment", "output hash", "correct", "differ from PyTorch",
                  "max difference (1e-9)", "MXCSR settings"], rows)

    out += conditions_and_memory(directory)
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()

    text = report(args.directory)
    (args.directory / "summary.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
