"""Tests for the host-side measurements, using fake energy counters."""

import os

from analysis import monitor


def fake_counter(root, directory, name, energy):
    path = root / directory
    path.mkdir()
    (path / "name").write_text(name + "\n")
    (path / "energy_uj").write_text(f"{energy}\n")
    (path / "max_energy_range_uj").write_text("1000000000\n")
    return path


def test_rapl_domains_are_found(tmp_path):
    fake_counter(tmp_path, "intel-rapl:0", "package-0", 5)
    fake_counter(tmp_path, "intel-rapl:0:0", "core", 5)
    fake_counter(tmp_path, "intel-rapl:1", "psys", 5)

    assert list(monitor.rapl_counters(tmp_path)) == ["package-0", "core"]


def test_energy_in_joules_with_wrap_around(tmp_path):
    counters = {"package-0": fake_counter(tmp_path, "intel-rapl:0", "package-0", 0)}

    assert monitor.energy_used(
        counters, {"package-0": 1_000_000}, {"package-0": 3_000_000}
    ) == {"package-0": 2.0}
    # The counter passed its maximum and started again.
    assert monitor.energy_used(
        counters, {"package-0": 999_000_000}, {"package-0": 1_000_000}
    ) == {"package-0": 2.0}


def test_cpu_time_grows_with_work():
    before = monitor.cpu_seconds(os.getpid())
    while monitor.cpu_seconds(os.getpid()) - before < 0.05:
        sum(range(10000))

    assert monitor.cpu_seconds(os.getpid()) > before
