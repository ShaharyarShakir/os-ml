"""The 8x8 handwritten digits dataset that ships with scikit-learn."""

import numpy as np
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split

# Pixels are integers from 0 to 16. Dividing by 16 scales them to [0, 1].
PIXEL_MAX = 16.0


def load_data(seed: int = 0):
    """Return x_train, x_test (float32, N x 64) and y_train, y_test (int64)."""
    digits = load_digits()
    x = digits.data.astype(np.float32) / PIXEL_MAX
    y = digits.target.astype(np.int64)
    # stratify keeps the share of each digit equal in both parts.
    return train_test_split(x, y, test_size=0.2, random_state=seed, stratify=y)
