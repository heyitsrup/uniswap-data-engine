import os
from typing import Dict, List, Optional
import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim 
import numpy as np
from dqn_network import DQNNetwork
from replay_buffer import ReplayBuffer

class DQNAgent:
    """
    Deep Q-Network agent for discrete-action AMM liquidity management.
    """

    def __init__(self, state_dim: int, action_dim: int, config: Dict, device: torch.device):
        self.state_dim  = state_dim
        self.action_dim = action_dim
        self.config     = config
        self.device     = device

        self.online_net = DQNNetwork(state_dim, action_dim, config['hidden_dims']).to(device)
        self.target_net = DQNNetwork(state_dim, action_dim, config['hidden_dims']).to(device)
        self._hard_update_target()
        self.target_net.eval()

        self.optimizer = optim.Adam(self.online_net.parameters(), lr=config['learning_rate'])

        self.buffer = ReplayBuffer(config['buffer_size'], state_dim, device)

        self.epsilon       = config['epsilon_start']
        self.train_steps   = 0
        self.loss_history: List[float] = []

    def select_action_masked(self, state: np.ndarray, valid_actions: list, training: bool = True) -> int:
        if training and np.random.random() < self.epsilon:
            return int(np.random.choice(valid_actions))

        with torch.no_grad():
            state_tensor = torch.FloatTensor(state).unsqueeze(0).to(self.device)
            q_values = self.online_net(state_tensor).squeeze(0)  # ← fix here

            masked_q = q_values.clone()
            invalid_actions = set(range(self.action_dim)) - set(valid_actions)
            for a in invalid_actions:
                masked_q[a] = float('-inf')

            return int(masked_q.argmax().item())

    def store_transition(self, state, action, reward, next_state, done):
        self.buffer.push(state, action, reward, next_state, done)

    def train_step(self) -> Optional[float]:
        """
        Sample a mini-batch and perform one gradient descent step.

        TD target:  y = r + gamma * max_a Q_target(s', a) * (1 - done)
        Loss:       Huber(Q_online(s, a), y)
        """
        if len(self.buffer) < self.config['min_buffer_size']:
            return None

        states, actions, rewards, next_states, dones = self.buffer.sample(
            self.config['batch_size']
        )

        q_current = self.online_net(states).gather(1, actions.unsqueeze(1)).squeeze(1)

        with torch.no_grad():
            q_next   = self.target_net(next_states).max(dim=1).values
            q_target = rewards + self.config['gamma'] * q_next * (1.0 - dones)

        loss = F.smooth_l1_loss(q_current, q_target)

        self.optimizer.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(self.online_net.parameters(), 1.0)
        self.optimizer.step()

        self.train_steps += 1

        if self.train_steps % self.config['target_update_freq'] == 0:
            self._hard_update_target()

        loss_val = loss.item()
        self.loss_history.append(loss_val)
        return loss_val

    def decay_epsilon(self, episode: int) -> None:
        """Linear decay from epsilon_start to epsilon_end over decay_episodes."""
        fraction       = min(episode / self.config['epsilon_decay_episodes'], 1.0)
        self.epsilon   = (
            self.config['epsilon_start']
            + fraction * (self.config['epsilon_end'] - self.config['epsilon_start'])
        )

    def _hard_update_target(self):
        self.target_net.load_state_dict(self.online_net.state_dict())

    def get_q_values(self, state: np.ndarray) -> np.ndarray:
        with torch.no_grad():
            s = torch.tensor(state, dtype=torch.float32, device=self.device).unsqueeze(0)
            return self.online_net(s).cpu().numpy().flatten()

    def save(self, path: str):
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        torch.save({
            'online_net'  : self.online_net.state_dict(),
            'target_net'  : self.target_net.state_dict(),
            'optimizer'   : self.optimizer.state_dict(),
            'epsilon'     : self.epsilon,
            'train_steps' : self.train_steps,
            'loss_history': self.loss_history,
            'config'      : self.config,
        }, path)

    def load(self, path: str):
        ckpt = torch.load(path, map_location=self.device)
        self.online_net.load_state_dict(ckpt['online_net'])
        self.target_net.load_state_dict(ckpt['target_net'])
        self.optimizer.load_state_dict(ckpt['optimizer'])
        self.epsilon     = ckpt['epsilon']
        self.train_steps = ckpt['train_steps']
        self.loss_history= ckpt['loss_history']
        print(f"Loaded checkpoint: {path}  (train_steps={self.train_steps}, ε={self.epsilon:.3f})")