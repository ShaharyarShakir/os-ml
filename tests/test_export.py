import numpy as np
import torch

from ml.export import HEADER, read_model, write_model
from ml.model import DigitsMLP


def test_model_has_expected_size():
    model = DigitsMLP()
    assert sum(p.numel() for p in model.parameters()) == 2410
    assert model(torch.zeros(3, 64)).shape == (3, 10)


def test_export_round_trip(tmp_path):
    torch.manual_seed(0)
    model = DigitsMLP()
    path = tmp_path / "model.bin"
    write_model(path, model)

    assert path.stat().st_size == HEADER.size + 2410 * 4

    expected = (model.fc1.weight, model.fc1.bias, model.fc2.weight, model.fc2.bias)
    for from_file, original in zip(read_model(path), expected):
        np.testing.assert_array_equal(from_file, original.detach().numpy())


def test_forward_applies_relu_between_layers():
    torch.manual_seed(0)
    model = DigitsMLP()
    x = torch.rand(5, 64)
    with torch.no_grad():
        expected = model.fc2(torch.relu(model.fc1(x)))
        torch.testing.assert_close(model(x), expected)
