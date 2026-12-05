"""Tests for the measurement harness and its statistics.

They check that the harness behaves correctly, never how fast anything is.
"""

import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from analysis.stats import compare, read_run, run_values, summarise

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"


def test_summarise():
    result = summarise(np.arange(101))  # 0, 1, ..., 100

    assert result == {
        "min": 0, "median": 50, "iqr": 50, "p90": 90, "p99": 99, "max": 100,
    }


def test_ticks_are_converted_to_time():
    header = {
        "load_ticks": 4000, "peak_rss_kib": 100,
        "cpu_before": 2, "cpu_after": 2,
    }
    ticks = {"forward": np.array([10, 20, 30]), "empty": np.array([2, 2, 2])}

    values = run_values(header, ticks, tsc_hz=2e9)

    assert values["forward_median_ns"] == 10  # 20 ticks at 2 ticks per ns
    assert values["empty_median_ns"] == 1
    assert values["load_us"] == 2
    assert values["migrated"] == 0


def test_compare():
    a = np.arange(100, 130)

    shifted = compare(a, a + 50)
    assert shifted["difference"] == 50
    assert shifted["low"] > 0 and shifted["p"] < 0.001

    same = compare(a, a)
    assert same["difference"] == 0
    assert same["low"] < 0 < same["high"] and same["p"] == 1.0


@pytest.mark.skipif(shutil.which("crux") is None, reason="crux not on PATH")
def test_bench_command(tmp_path):
    subprocess.run(["crux", "build", "--release"], cwd=ROOT / "linux", check=True)
    program = ROOT / "linux" / ".crux" / "build" / "release" / "os-ml-linux"
    output = tmp_path / "run.csv"
    command = [program, "bench", ARTIFACTS / "model.bin",
               ARTIFACTS / "testset.bin", output, "500", "10", "1000"]

    subprocess.run(command, check=True)
    header, ticks = read_run(output)

    assert header["samples"] == 500 and header["warmup"] == 10
    assert header["tsc_hz"] > 1e8
    assert header["loop_passes"] == 1000 and header["loop_ticks"] > 0
    # A forward pass must take longer than an empty region.
    assert np.median(ticks["forward"]) > np.median(ticks["empty"]) > 0

    # Raw data must not be overwritten.
    assert subprocess.run(command, capture_output=True).returncode != 0
