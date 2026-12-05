"""Binary files that the C code will read.

All numbers are little-endian, which is the byte order of x86_64.

Model file:
    4 bytes   magic "MLP1"
    4 x u32   version, n_in, n_hidden, n_out
    float32   w1 (n_hidden x n_in, row by row)
    float32   b1 (n_hidden)
    float32   w2 (n_out x n_hidden, row by row)
    float32   b2 (n_out)

Test file:
    4 bytes   magic "TST1"
    4 x u32   version, n_samples, n_in, n_out
    float32   inputs (n_samples x n_in)
    float32   PyTorch outputs (n_samples x n_out)
    u32       true labels (n_samples)
"""

import struct
from pathlib import Path

import numpy as np

MODEL_MAGIC = b"MLP1"
TEST_MAGIC = b"TST1"
VERSION = 1
HEADER = struct.Struct("<4s4I")  # 20 bytes


def _floats(array) -> bytes:
    return np.ascontiguousarray(array, dtype="<f4").tobytes()


def write_model(path: Path, model) -> None:
    """Write a model that has two linear layers named fc1 and fc2."""
    w1 = model.fc1.weight.detach().numpy()
    b1 = model.fc1.bias.detach().numpy()
    w2 = model.fc2.weight.detach().numpy()
    b2 = model.fc2.bias.detach().numpy()

    n_hidden, n_in = w1.shape
    n_out = w2.shape[0]

    header = HEADER.pack(MODEL_MAGIC, VERSION, n_in, n_hidden, n_out)
    body = b"".join(_floats(a) for a in (w1, b1, w2, b2))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + body)


def read_model(path: Path):
    """Read a model file back. Returns (w1, b1, w2, b2) as NumPy arrays."""
    data = path.read_bytes()
    magic, version, n_in, n_hidden, n_out = HEADER.unpack_from(data)
    if magic != MODEL_MAGIC or version != VERSION:
        raise ValueError(f"{path} is not a version {VERSION} model file")

    shapes = [(n_hidden, n_in), (n_hidden,), (n_out, n_hidden), (n_out,)]
    expected = HEADER.size + 4 * sum(int(np.prod(s)) for s in shapes)
    if len(data) != expected:
        raise ValueError(f"{path} has {len(data)} bytes, expected {expected}")

    arrays = []
    offset = HEADER.size
    for shape in shapes:
        count = int(np.prod(shape))
        flat = np.frombuffer(data, dtype="<f4", count=count, offset=offset)
        arrays.append(flat.reshape(shape))
        offset += 4 * count
    return tuple(arrays)


def write_testset(path: Path, inputs, outputs, labels) -> None:
    """Write inputs, the outputs PyTorch gave for them, and the true labels."""
    n_samples, n_in = inputs.shape
    n_out = outputs.shape[1]
    if len(outputs) != n_samples or len(labels) != n_samples:
        raise ValueError("inputs, outputs and labels differ in length")

    header = HEADER.pack(TEST_MAGIC, VERSION, n_samples, n_in, n_out)
    body = _floats(inputs) + _floats(outputs)
    body += np.ascontiguousarray(labels, dtype="<u4").tobytes()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + body)
