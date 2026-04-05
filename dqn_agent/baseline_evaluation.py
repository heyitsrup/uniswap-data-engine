from typing import Dict
from matplotlib import pyplot as plt
import numpy as np
from config import ENV_CONFIG, RANDOM_SEED
from dqn_environment import AMMEnvironment
from dqn_agent import DQNAgent

def evaluate_agent(agent: DQNAgent, env: AMMEnvironment, seed: int = RANDOM_SEED) -> Dict:
    """Run one greedy evaluation episode."""
    state, _ = env.reset(seed=seed)
    done = False
    records = dict(rewards=[], fees=[], il=[], values=[], actions=[], q_values=[])

    while not done:
        action   = agent.select_action_masked(state, env.get_valid_actions(), training=False)
        q_vals   = agent.get_q_values(state)
        state, reward, terminated, truncated, info = env.step(action)
        done = terminated or truncated

        records['rewards'].append(reward)
        records['fees'].append(info['fees_earned'])
        records['il'].append(info['impermanent_loss'])
        records['values'].append(info['total_value'])
        records['actions'].append(action)
        records['q_values'].append(q_vals)

    records['stats'] = env.get_episode_statistics()
    records['name']  = 'DQN Agent'
    return records


def run_baseline(strategy, env: AMMEnvironment, seed: int = RANDOM_SEED) -> Dict:
    """Run one episode for a baseline strategy."""
    strategy.reset()
    state, _ = env.reset(seed=seed)
    done = False
    records = dict(rewards=[], fees=[], il=[], values=[], actions=[])

    while not done:
        action = strategy.get_action(state)
        state, reward, terminated, truncated, info = env.step(action)
        done = terminated or truncated
        records['rewards'].append(reward)
        records['fees'].append(info['fees_earned'])
        records['il'].append(info['impermanent_loss'])
        records['values'].append(info['total_value'])
        records['actions'].append(action)

    records['stats'] = env.get_episode_statistics()
    records['name']  = strategy.name
    return records

def strategy_comparison_evaluation(all_results: Dict[str, Dict]):
    colors    = plt.rcParams['axes.prop_cycle'].by_key()['color']
    color_map = {n: colors[i % len(colors)] for i, n in enumerate(all_results)}
    color_map['DQN Agent'] = 'black'
    lw_map    = {n: (2.5 if n == 'DQN Agent' else 1.2) for n in all_results}
    ls_map    = {n: ('-'  if n == 'DQN Agent' else '--') for n in all_results}

    fig, axes = plt.subplots(2, 2, figsize=(16, 11))
    fig.suptitle('DQN Agent vs Baselines — Evaluation Episode', fontsize=14, fontweight='bold')

    titles  = ['Portfolio Value ($)', 'Cumulative Reward', 'Cumulative Fees ($)', 'Cumulative IL ($)']
    keys    = ['values', 'rewards', 'fees', 'il']
    ylabels = ['Value ($)', 'Reward', 'Fees ($)', 'IL ($)']

    for ax, title, key, ylabel in zip(axes.flat, titles, keys, ylabels):
        for name, r in all_results.items():
            y = np.cumsum(r[key]) if key in ('rewards', 'fees', 'il') else r[key]
            ax.plot(y, label=name, color=color_map[name],
                    linewidth=lw_map[name], linestyle=ls_map[name])
        if key == 'values':
            ax.axhline(ENV_CONFIG['initial_capital'], color='grey', lw=0.8,
                    ls=':', alpha=0.7, label='Initial capital')
        ax.axhline(0, color='black', lw=0.5, ls='--', alpha=0.3)
        ax.set_title(title); ax.set_xlabel('Step'); ax.set_ylabel(ylabel)
        ax.legend(fontsize=7)

    plt.tight_layout()
    plt.show()