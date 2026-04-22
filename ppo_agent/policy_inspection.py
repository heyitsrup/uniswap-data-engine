from typing import Optional

import numpy as np
import torch as th
import matplotlib.pyplot as plt
plt.style.use('seaborn-v0_8-darkgrid')
from gym_environment import RANDOM_SEED
from .config import STATE_FEATURE_NAMES, ACTION_LABELS
from stable_baselines3.common.utils import obs_as_tensor

def get_action_probs(ppo_model, obs_np: np.ndarray) -> np.ndarray:
    """Return softmax action probabilities for a single observation."""    
    obs_th = obs_as_tensor(obs_np[None], ppo_model.device)
    with th.no_grad():
        dist = ppo_model.policy.get_distribution(obs_th)
        probs = dist.distribution.probs.cpu().numpy()[0]
    return probs

def inspect_policy(ppo_model, eval_env):
    """Run a single episode in eval_env, recording action probabilities and states."""
    # CHANGE 1: Unpack the tuple (obs, info)
    obs, info = eval_env.reset(seed=RANDOM_SEED) 
    all_probs, all_obs = [], []
    done = False

    while not done:
        probs = get_action_probs(ppo_model, obs)
        all_probs.append(probs)
        all_obs.append(obs)
        action = np.argmax(probs)
        
        # CHANGE 2: Gymnasium step returns 5 values (terminated and truncated)
        obs, reward, terminated, truncated, info = eval_env.step(action)
        done = terminated or truncated # Combine them into your loop condition

    all_probs = np.array(all_probs)
    all_obs   = np.array(all_obs)
    return all_probs, all_obs

def plot_policy_inspection(all_probs: np.ndarray, save_path: Optional[str] = None):
    fig, axes = plt.subplots(1, 2, figsize=(16, 5))
    fig.suptitle('Policy Inspection', fontsize=13, fontweight='bold')

    # 1. Action probability heatmap over time
    ax = axes[0]
    im = ax.imshow(all_probs.T, aspect='auto', cmap='YlOrRd', vmin=0, vmax=1,
                interpolation='nearest')
    ax.set_yticks(range(7))
    ax.set_yticklabels([ACTION_LABELS[i] for i in range(7)], fontsize=8)
    ax.set_xlabel('Step')
    ax.set_title('Action Probabilities Over Evaluation Episode')
    plt.colorbar(im, ax=ax, label='Probability')

    # 2. Mean action probability per action (overall disposition)
    ax = axes[1]
    mean_probs = all_probs.mean(axis=0)
    bars = ax.barh(
        [ACTION_LABELS[i] for i in range(7)],
        mean_probs,
        color=['#4472C4', '#70AD47', '#70AD47', '#70AD47',
            '#FF0000', '#FF0000', '#FF0000'],
        alpha=0.85,
        edgecolor='white',
    )
    for bar, p in zip(bars, mean_probs):
        ax.text(bar.get_width() + 0.005, bar.get_y() + bar.get_height()/2,
                f'{p:.3f}', va='center', fontsize=8)
    ax.set_xlim(0, 1)
    ax.set_title('Mean Action Probability (Policy Bias)')
    ax.set_xlabel('Mean Probability')
    ax.grid(True, alpha=0.3, axis='x')

    plt.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches="tight")
        print(f"Evaluation figure saved -> {save_path}")
    plt.show()

    print('\nMost favoured action :', ACTION_LABELS[int(mean_probs.argmax())])
    print('Least favoured action:', ACTION_LABELS[int(mean_probs.argmin())])

def plot_feature_action_correlation(all_probs: np.ndarray, all_obs: np.ndarray, save_path: Optional[str] = None):
    chosen_actions = np.argmax(all_probs, axis=1)
    if all_obs.shape[1] == len(STATE_FEATURE_NAMES):
        corr = np.corrcoef(all_obs.T, chosen_actions)[-1, :-1]

        fig, ax = plt.subplots(figsize=(10, 5))
        bar_colors = ['#E74C3C' if c < 0 else '#2ECC71' for c in corr]
        ax.barh(STATE_FEATURE_NAMES, corr, color=bar_colors, alpha=0.85, edgecolor='white')
        ax.axvline(0, color='black', linewidth=0.8)
        ax.set_title('Feature–Action Correlation\n(positive = feature pushes toward higher-index actions)',
                    fontsize=11)
        ax.set_xlabel('Pearson Correlation with Chosen Action Index')
        ax.grid(True, alpha=0.3, axis='x')
        plt.tight_layout()
        if save_path:
            fig.savefig(save_path, dpi=150, bbox_inches="tight")
            print(f"Evaluation figure saved -> {save_path}")
        plt.show()
    else:
        print(f'State dim mismatch ({all_obs.shape[1]} vs {len(STATE_FEATURE_NAMES)}) — skipping correlation plot.')
