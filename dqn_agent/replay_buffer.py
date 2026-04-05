import numpy as np
import torch
import torch.nn as nn
from typing import Tuple

class ReplayBuffer:
    """
    Fixed-size circular experience replay buffer.

    Arrays are pre-allocated for memory efficiency.
    Returns PyTorch tensors on sample() for direct use in the training step.
    """

    def __init__(self, capacity: int, state_dim: int, device: torch.device):
        self.capacity = capacity
        self.device   = device
        self.ptr      = 0       # write pointer
        self.size     = 0       # current fill level

        self.states      = np.zeros((capacity, state_dim), dtype=np.float32)
        self.actions     = np.zeros((capacity,),            dtype=np.int64)
        self.rewards     = np.zeros((capacity,),            dtype=np.float32)
        self.next_states = np.zeros((capacity, state_dim), dtype=np.float32)
        self.dones       = np.zeros((capacity,),            dtype=np.float32)

    def push(self, state, action, reward, next_state, done):
        self.states[self.ptr]      = state
        self.actions[self.ptr]     = action
        self.rewards[self.ptr]     = reward
        self.next_states[self.ptr] = next_state
        self.dones[self.ptr]       = float(done)
        self.ptr  = (self.ptr + 1) % self.capacity
        self.size = min(self.size + 1, self.capacity)

    def sample(self, batch_size: int) -> Tuple[torch.Tensor, ...]:
        idx = np.random.randint(0, self.size, size=batch_size)
        return (
            torch.tensor(self.states[idx],      device=self.device),
            torch.tensor(self.actions[idx],     device=self.device),
            torch.tensor(self.rewards[idx],     device=self.device),
            torch.tensor(self.next_states[idx], device=self.device),
            torch.tensor(self.dones[idx],       device=self.device),
        )

    def __len__(self):
        return self.size