"""Tests for the C engine.

The unit tests compile engine/engine.c into a shared library and call it with
ctypes. The last test builds the real Linux program with Crux and compares its
outputs with the PyTorch outputs in artifacts/testset.bin.
"""

import ctypes as ct
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from ml.export import HEADER

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"

# Largest accepted difference between a C output and the PyTorch output.
TOLERANCE = 1e-4

FloatPtr = ct.POINTER(ct.c_float)


class Mlp(ct.Structure):
    """Mirrors struct mlp in engine.h."""

    _fields_ = [
        ("n_in", ct.c_size_t),
        ("n_hidden", ct.c_size_t),
        ("n_out", ct.c_size_t),
        ("w1", FloatPtr),
        ("b1", FloatPtr),
        ("w2", FloatPtr),
        ("b2", FloatPtr),
    ]


def ptr(array):
    assert array.dtype == np.float32 and array.flags.c_contiguous
    return array.ctypes.data_as(FloatPtr)


def floats(values):
    return np.array(values, dtype=np.float32)


@pytest.fixture(scope="module")
def engine(tmp_path_factory):
    library = tmp_path_factory.mktemp("engine") / "engine.so"
    subprocess.run(
        ["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-shared", "-fPIC",
         "-o", str(library), str(ROOT / "engine" / "engine.c")],
        check=True,
    )
    lib = ct.CDLL(str(library))

    size = ct.c_size_t
    lib.linear.argtypes = [FloatPtr] * 4 + [size, size]
    lib.linear.restype = None
    lib.relu.argtypes = [FloatPtr, size]
    lib.relu.restype = None
    lib.argmax.argtypes = [FloatPtr, size]
    lib.argmax.restype = size
    lib.mlp_parse.argtypes = [ct.POINTER(Mlp), ct.c_void_p, size]
    lib.mlp_parse.restype = ct.c_int
    return lib


def test_linear(engine):
    # Not square, so swapping rows and columns gives a wrong answer.
    w = floats([[1, 2, 3], [4, 5, 6]])
    b = floats([10, 20])
    x = floats([1, 0, -1])
    y = floats([99, 99])  # old contents must be overwritten, not added to

    engine.linear(ptr(w), ptr(b), ptr(x), ptr(y), 3, 2)

    np.testing.assert_array_equal(y, [8, 18])


def test_relu(engine):
    x = floats([-2.5, 0, 3.5, -0.1, 7])
    engine.relu(ptr(x), 4)  # the last value is outside the range

    np.testing.assert_array_equal(x, floats([0, 0, 3.5, 0, 7]))


@pytest.mark.parametrize(
    "values, expected",
    [([1, 5, 2], 1), ([-3, -1, -2], 1), ([4, 9, 9], 1), ([1, 2, 3], 2), ([7], 0)],
)
def test_argmax(engine, values, expected):
    x = floats(values)
    assert engine.argmax(ptr(x), len(values)) == expected


def test_parse_model(engine):
    data = np.fromfile(ARTIFACTS / "model.bin", dtype=np.uint8)
    model = Mlp()

    assert engine.mlp_parse(model, data.ctypes.data, data.size) == 0
    assert (model.n_in, model.n_hidden, model.n_out) == (64, 32, 10)

    # Truncated file, then wrong magic.
    assert engine.mlp_parse(model, data.ctypes.data, data.size - 4) == -1
    data[0] = 0
    assert engine.mlp_parse(model, data.ctypes.data, data.size) == -1


@pytest.mark.skipif(shutil.which("crux") is None, reason="crux not on PATH")
def test_linux_program_matches_pytorch(tmp_path):
    # Build first, so a stale program is never tested.
    subprocess.run(["crux", "build", "--release"], cwd=ROOT / "linux", check=True)
    program = ROOT / "linux" / ".crux" / "build" / "release" / "os-ml-linux"
    outputs_path = tmp_path / "outputs.bin"

    subprocess.run(
        [program, ARTIFACTS / "model.bin", ARTIFACTS / "testset.bin", outputs_path],
        check=True,
    )

    data = (ARTIFACTS / "testset.bin").read_bytes()
    _, _, n_samples, n_in, n_out = HEADER.unpack_from(data)
    expected = np.frombuffer(
        data, dtype="<f4", count=n_samples * n_out,
        offset=HEADER.size + 4 * n_samples * n_in,
    ).reshape(n_samples, n_out)
    actual = np.fromfile(outputs_path, dtype="<f4").reshape(n_samples, n_out)

    np.testing.assert_allclose(actual, expected, rtol=0, atol=TOLERANCE)
    np.testing.assert_array_equal(actual.argmax(1), expected.argmax(1))
