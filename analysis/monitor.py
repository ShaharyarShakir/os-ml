"""Measure a running program or virtual machine from the host.

The program prints marker lines around a fixed workload. When each marker
arrives, we read its CPU time and the processor's energy counters.

Energy comes from RAPL, counters in the Intel CPU. They cover the whole
processor chip, including everything else running at the time.
"""

import os
import time
from pathlib import Path

RAPL_ROOT = Path("/sys/class/powercap")
DOMAINS = ("package-0", "core")  # the whole chip, and its CPU cores
CLOCK_TICKS = os.sysconf("SC_CLK_TCK")


def rapl_counters(root: Path = RAPL_ROOT) -> dict:
    """{domain name: directory} for the energy counters we use."""
    counters = {}
    for directory in sorted(root.glob("intel-rapl:*")):
        name = (directory / "name").read_text().strip()
        if name in DOMAINS:
            counters.setdefault(name, directory)
    return counters


def read_energy(counters: dict) -> dict:
    """{domain: microjoules}. Empty if a counter cannot be read (needs root)."""
    try:
        return {
            name: int((directory / "energy_uj").read_text())
            for name, directory in counters.items()
        }
    except PermissionError:
        return {}


def energy_used(counters: dict, before: dict, after: dict) -> dict:
    """{domain: joules}. A counter restarts at zero after its maximum."""
    used = {}
    for name in before:
        difference = after[name] - before[name]
        if difference < 0:
            difference += int((counters[name] / "max_energy_range_uj").read_text())
        used[name] = difference / 1e6
    return used


def cpu_seconds(pid: int) -> float:
    """CPU time used so far by all threads of a process, including guest time."""
    # The name field may contain spaces, so split after its closing bracket.
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(") ", 1)[1].split()
    return (int(fields[11]) + int(fields[12])) / CLOCK_TICKS  # utime + stime


def frequency_mhz(cpu):
    """The clock speed Linux reports for a CPU now, or None."""
    if cpu is None:
        return None
    try:
        path = f"/sys/devices/system/cpu/cpu{cpu}/cpufreq/scaling_cur_freq"
        return int(Path(path).read_text()) / 1000
    except OSError:
        return None


def snapshot(pid: int, counters: dict, cpu=None):
    return time.monotonic(), cpu_seconds(pid), read_energy(counters), frequency_mhz(cpu)


def window(counters: dict, begin, end) -> dict:
    """What happened between two snapshots."""
    result = {"wall_s": end[0] - begin[0], "cpu_s": end[1] - begin[1]}
    for name, joules in energy_used(counters, begin[2], end[2]).items():
        result[f"{name.split('-')[0]}_j"] = joules
    if len(end) > 3 and end[3] is not None:
        result["cpu_mhz"] = end[3]  # sampled once, as the workload ends
    return result


def idle_power(counters: dict, seconds: float) -> dict:
    """{domain: watts} while this script only sleeps."""
    before = read_energy(counters)
    start = time.monotonic()
    time.sleep(seconds)
    after = read_energy(counters)
    elapsed = time.monotonic() - start
    return {
        name: joules / elapsed
        for name, joules in energy_used(counters, before, after).items()
    }
