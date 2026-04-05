import matplotlib.pyplot as plt
import numpy as np
from typing import Dict
import pandas as pd

def plot_learning_curves(metrics: Dict) -> None:
    episodes = np.arange(1, len(metrics['episode_rewards']) + 1)
    W = 50

    def roll(x):
        return pd.Series(x).rolling(W, min_periods=1).mean().values

    fig, axes = plt.subplots(2, 2, figsize=(15, 10))
    fig.suptitle('DQN Training Diagnostics', fontsize=14, fontweight='bold')

    # Cumulative reward
    ax = axes[0, 0]
    ax.plot(episodes, metrics['episode_rewards'], alpha=0.25, color='steelblue', lw=0.7)
    ax.plot(episodes, roll(metrics['episode_rewards']), color='steelblue', lw=2,
            label=f'{W}-ep rolling mean')
    ax.axhline(0, color='black', lw=0.8, ls='--', alpha=0.4)
    ax.set_title('Cumulative Reward per Episode')
    ax.set_xlabel('Episode'); ax.set_ylabel('Reward'); ax.legend(fontsize=9)

    # Training loss
    ax = axes[0, 1]
    ax.plot(episodes, metrics['loss_per_episode'], alpha=0.25, color='tomato', lw=0.7)
    ax.plot(episodes, roll(metrics['loss_per_episode']), color='tomato', lw=2,
            label=f'{W}-ep rolling mean')
    ax.set_title('Mean Training Loss per Episode')
    ax.set_xlabel('Episode'); ax.set_ylabel('Huber Loss'); ax.legend(fontsize=9)

    # Epsilon decay
    ax = axes[1, 0]
    ax.plot(episodes, metrics['epsilon_history'], color='darkorange', lw=1.5)
    ax.set_title('Exploration Rate (ε) Decay')
    ax.set_xlabel('Episode'); ax.set_ylabel('Epsilon'); ax.set_ylim(0, 1.05)

    # Portfolio return
    ax = axes[1, 1]
    ax.plot(episodes, metrics['episode_returns'], alpha=0.25, color='seagreen', lw=0.7)
    ax.plot(episodes, roll(metrics['episode_returns']), color='seagreen', lw=2,
            label=f'{W}-ep rolling mean')
    ax.axhline(0, color='black', lw=0.8, ls='--', alpha=0.4)
    ax.set_title('Portfolio Return (%) per Episode')
    ax.set_xlabel('Episode'); ax.set_ylabel('Return (%)'); ax.legend(fontsize=9)

    plt.tight_layout()
    plt.show()

    n = len(metrics['episode_rewards'])
    print(f"\nTraining summary ({n} episodes):")
    print(f"  Final epsilon              : {metrics['epsilon_history'][-1]:.3f}")
    print(f"  Mean reward (all)          : {np.mean(metrics['episode_rewards']):+.4f}")
    print(f"  Mean reward (last {W})      : {np.mean(metrics['episode_rewards'][-W:]):+.4f}")
    print(f"  Best single-episode reward : {np.max(metrics['episode_rewards']):+.4f}")
    print(f"  Mean return (last {W})      : {np.mean(metrics['episode_returns'][-W:]):+.2f}%")
    print(f"  Mean loss (last {W})        : {np.mean(metrics['loss_per_episode'][-W:]):.6f}")