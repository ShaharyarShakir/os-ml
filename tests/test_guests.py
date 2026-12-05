"""Boot both guests and compare them with the native program.

These check that everything runs and gives identical outputs, never how fast.
They need KVM and the tools from 'nix develop'.
"""

import os
import subprocess
from pathlib import Path

import pytest

from analysis import disasm, images
from analysis.stats import parse_report, read_run

pytestmark = pytest.mark.skipif(
    "GUEST_KERNEL" not in os.environ or not Path("/dev/kvm").exists(),
    reason="needs 'nix develop' and /dev/kvm",
)


@pytest.fixture(scope="module")
def native(tmp_path_factory):
    images.build()
    output = tmp_path_factory.mktemp("native") / "run.csv"
    subprocess.run(
        [images.PROGRAM, "bench", images.MODEL, images.TESTSET, output,
         str(images.SAMPLES), str(images.WARMUP)],
        check=True,
    )
    return read_run(output)[0]


@pytest.mark.parametrize("iso", [images.BARE_ISO, images.GUEST_ISO], ids=["bare", "guest"])
def test_guest_matches_native(native, iso):
    report, _, measured = images.boot(iso)
    header, ticks = parse_report(report)

    assert measured["boot_ms"] > 0
    assert measured["wall_s"] > 0 and measured["cpu_s"] > 0
    assert header["loop_passes"] == 2000000
    assert ticks["forward"].min() > 0
    # Bit-identical outputs, and the same floating-point settings.
    for key in ("output_hash", "correct", "disagree", "max_diff_e9"):
        assert header[key] == native[key]
    assert header["mxcsr"] & ~0x3F == native["mxcsr"] & ~0x3F == 0x1F80
    assert header["disagree"] == 0


def test_engine_machine_code_is_identical(native):
    compared = disasm.compare()

    assert compared["bench_forward"][0], "bench_forward was not found"
    for name, (linux, bare) in compared.items():
        assert linux == bare, f"{name} differs between the builds"
