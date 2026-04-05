import torch
import torch.nn as nn
from typing import List

class DQNNetwork(nn.Module):
    """
    Fully-connected Q-network with LayerNorm hidden layers.

    Parameters
    ----------
    state_dim   : dimension of input state vector
    action_dim  : number of discrete actions (one output per action)
    hidden_dims : list of hidden layer widths, e.g. [128, 128]
    """

    def __init__(self, state_dim: int, action_dim: int, hidden_dims: List[int]):
        super().__init__()

        layers = []
        in_dim = state_dim
        for h in hidden_dims:
            layers += [nn.Linear(in_dim, h), nn.LayerNorm(h), nn.ReLU()]
            in_dim = h
        layers.append(nn.Linear(in_dim, action_dim))
        self.net = nn.Sequential(*layers)

        for m in self.modules():
            if isinstance(m, nn.Linear):
                nn.init.xavier_uniform_(m.weight)
                nn.init.zeros_(m.bias)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)