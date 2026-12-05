import marimo

__generated_with = "0.26.0"
app = marimo.App()


@app.cell
def _():
    import hashlib
    import sys

    import marimo as mo

    ROOT = mo.notebook_dir().parent
    sys.path.insert(0, str(ROOT))

    import numpy as np
    import torch

    from ml.data import load_data
    from ml.export import read_model, write_model, write_testset
    from ml.model import DigitsMLP

    return (
        DigitsMLP,
        ROOT,
        hashlib,
        load_data,
        mo,
        np,
        read_model,
        torch,
        write_model,
        write_testset,
    )


@app.cell
def _(mo):
    mo.md("""
    # Milestone 1: train and export the digit classifier

    Network: 64 inputs, 32 hidden neurons with ReLU, 10 outputs.
    """)
    return


@app.cell
def _(load_data, torch):
    SEED = 0
    x_train, x_test, y_train, y_test = load_data(SEED)

    x_train_t = torch.from_numpy(x_train)
    y_train_t = torch.from_numpy(y_train)
    x_test_t = torch.from_numpy(x_test)
    y_test_t = torch.from_numpy(y_test)
    print(f"train: {len(x_train)} images, test: {len(x_test)} images")
    return SEED, x_test, x_test_t, x_train_t, y_test, y_test_t, y_train_t


@app.cell
def _(DigitsMLP, SEED, torch, x_train_t, y_train_t):
    EPOCHS = 100
    BATCH_SIZE = 64
    LEARNING_RATE = 0.01

    # Same seed and one thread, so repeated runs on this machine match.
    torch.manual_seed(SEED)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)

    model = DigitsMLP()
    _optimizer = torch.optim.Adam(model.parameters(), lr=LEARNING_RATE)
    _loss_fn = torch.nn.CrossEntropyLoss()

    losses = []
    for _epoch in range(EPOCHS):
        _total = 0.0
        for _batch in torch.randperm(len(x_train_t)).split(BATCH_SIZE):
            _optimizer.zero_grad()
            _loss = _loss_fn(model(x_train_t[_batch]), y_train_t[_batch])
            _loss.backward()
            _optimizer.step()
            _total += _loss.item() * len(_batch)
        losses.append(_total / len(x_train_t))

    model.eval()
    print(f"loss: first epoch {losses[0]:.4f}, last epoch {losses[-1]:.4f}")
    return (model,)


@app.cell
def _(model, torch, x_test_t, y_test_t):
    with torch.no_grad():
        test_outputs = model(x_test_t)

    accuracy = (test_outputs.argmax(dim=1) == y_test_t).float().mean().item()
    n_params = sum(p.numel() for p in model.parameters())
    print(f"test accuracy: {accuracy:.4f}")
    print(f"parameters: {n_params}")
    return (test_outputs,)


@app.cell
def _(
    ROOT,
    hashlib,
    model,
    test_outputs,
    write_model,
    write_testset,
    x_test,
    y_test,
):
    model_path = ROOT / "artifacts" / "model.bin"
    test_path = ROOT / "artifacts" / "testset.bin"

    write_model(model_path, model)
    write_testset(test_path, x_test, test_outputs.numpy(), y_test)

    # The hash identifies exactly which weights an experiment used.
    for _path in (model_path, test_path):
        _digest = hashlib.sha256(_path.read_bytes()).hexdigest()
        print(f"{_path.name}: {_path.stat().st_size} bytes, sha256 {_digest}")
    return (model_path,)


@app.cell
def _(model_path, np, read_model, test_outputs, x_test):
    # Check the file itself: redo the forward pass using only what is in it.
    _w1, _b1, _w2, _b2 = read_model(model_path)
    _hidden = np.maximum(x_test @ _w1.T + _b1, 0.0)
    _from_file = _hidden @ _w2.T + _b2

    max_error = float(np.abs(_from_file - test_outputs.numpy()).max())
    print(f"largest difference from PyTorch: {max_error:.2e}")
    assert max_error < 1e-4, "exported weights do not reproduce PyTorch"
    return


if __name__ == "__main__":
    app.run()
