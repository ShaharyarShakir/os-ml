"""
The digit classifier: 64 inputs, 32 neurons, 10 outputs.
"""

import torch 
from torch import nn


class DigitsMLP(nn.Module):
    def __init__(self):
        super().__init__()
        self.fc1 = nn.Linear(64,32)
        self.fc2 = nn.Linear(32,10)

    def forward(self,x):
        hidden = torch.relu(self.fc1(x))
        return self.fc2(hidden)