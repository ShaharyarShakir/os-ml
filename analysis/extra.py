"""Checks added after the final run was seen (post hoc).

    uv run python -m analysis.extra results/NAME

1. Mean latency per pass, which includes the slow passes a median ignores.
2. How much slow passes add: per pass, the time by which passes slower than
   2 us exceed the run's median; and how often a pass takes over 5 us.
3. The main comparisons again, leaving out rounds in which the machine used much
   more power while idle. The main results still use every round.

Saves extra.md next to the data.
"""

import argparse
from pathlib import Path

import numpy as np

from analysis import stats

# A round counts as busy above this idle package power. Chosen after looking at
# conditions.csv: rounds were either near 2.5 W or near 6.5 W, with one at 4.1 W.
BUSY_WATTS = 5.0

# Thresholds for "slow", well above the 99th percentile of a typical run.
SLOW_NS = 2000
VERY_SLOW_NS = 5000

KEYS = ("forward_median_ns", "forward_p99_ns", "loop_s_inside",
        "package_energy_per_inference_uj")
PAIRS = (("guest", "bare"), ("native", "guest"), ("native", "bare"))


def busy_rounds(directory: Path) -> set[int]:
    lines = (directory / "conditions.csv").read_text().splitlines()
    columns = lines[0].split(",")
    rows = [dict(zip(columns, line.split(","))) for line in lines[1:]]
    return {int(r["round"]) for r in rows
            if float(r["idle_package_w"]) > BUSY_WATTS}


def report(directory: Path) -> str:
    raw, tsc_hz = stats.load_runs(directory)
    values = stats.all_values(directory, raw, tsc_hz)

    out = [f"# Post-hoc checks: {directory.name}", "",
           "## Mean forward pass: median across runs [lowest, highest], ns", ""]
    rows = []
    for name, runs in raw.items():
        means = [ticks["forward"].mean() * 1e9 / tsc_hz for _, ticks in runs]
        rows.append([name, f"{np.median(means):.4g} "
                           f"[{min(means):.4g}, {max(means):.4g}]"])
    out += stats.table(["environment", "mean"], rows)

    out += ["", f"## Slow passes: median across runs", "",
            f"Excess: for passes slower than {SLOW_NS / 1000:g} us, the time "
            "above the run's median, divided by all passes. Rate: passes "
            f"slower than {VERY_SLOW_NS / 1000:g} us per second of timed work.",
            ""]
    rows = []
    for name, runs in raw.items():
        excess, rate = [], []
        for _, ticks in runs:
            ns = ticks["forward"] * 1e9 / tsc_hz
            above = ns[ns > SLOW_NS] - np.median(ns)
            excess.append(above.sum() / len(ns))
            rate.append(np.sum(ns > VERY_SLOW_NS) / (ns.sum() / 1e9))
        rows.append([name, f"{np.median(excess):.3g}", f"{np.median(rate):.3g}"])
    out += stats.table(["environment", "excess ns per pass", "per second"], rows)

    busy = busy_rounds(directory)
    out += ["", f"## Without rounds {sorted(busy)} (idle power above "
                f"{BUSY_WATTS} W)", ""]
    rows = []
    for first, second in PAIRS:
        for key in KEYS:
            kept = {}
            for name in (first, second):
                numbers = [stats.round_of(p)
                           for p in stats.run_files(directory, name)]
                kept[name] = [v[key] for n, v in zip(numbers, values[name])
                              if n not in busy]
            c = stats.compare(kept[first], kept[second])
            rows.append([f"{second} - {first}", key, f"{c['difference']:+.4g}",
                         f"[{c['low']:+.4g}, {c['high']:+.4g}]", f"{c['p']:.4f}"])
    out += stats.table(["pair", "value", "difference", "95% interval", "p"], rows)
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()

    text = report(args.directory)
    (args.directory / "extra.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
