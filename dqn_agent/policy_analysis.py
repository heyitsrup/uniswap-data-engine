from typing import Dict
from matplotlib import pyplot as plt, gridspec
import numpy as np

from config import ENV_CONFIG

action_labels = {
    0: 'Hold', 1: 'Add 25%', 2: 'Add 50%', 3: 'Add 100%',
    4: 'Remove 25%', 5: 'Remove 50%', 6: 'Remove 100%',
}
action_colors_map = {
    0: 'grey', 1: 'limegreen', 2: 'green', 3: 'darkgreen',
    4: 'lightsalmon', 5: 'tomato', 6: 'darkred',
}

def plot_policy_analysis(all_results: Dict[str, Dict]):
    dqn_actions  = all_results['DQN Agent']['actions']
    dqn_q_values = np.array(all_results['DQN Agent']['q_values'])   # (steps, 7)
    dqn_values   = all_results['DQN Agent']['values']

    fig = plt.figure(figsize=(16, 14))
    gs  = gridspec.GridSpec(3, 2, figure=fig, hspace=0.48, wspace=0.32)

    # 1. Action frequency
    ax1 = fig.add_subplot(gs[0, 0])
    counts = np.bincount(dqn_actions, minlength=7)
    bars = ax1.bar([action_labels[i] for i in range(7)], counts,
                color=[action_colors_map[i] for i in range(7)],
                edgecolor='black', linewidth=0.5, alpha=0.85)
    ax1.bar_label(bars, fmt='%d', fontsize=9)
    ax1.set_title('DQN Action Frequency', fontweight='bold')
    ax1.set_xticklabels([action_labels[i] for i in range(7)], rotation=25, ha='right', fontsize=8)
    ax1.set_ylabel('Count')

    # 2. Action comparison: DQN vs best baseline
    ax2 = fig.add_subplot(gs[0, 1])
    best_base_name = max(
        (n for n in all_results if n != 'DQN Agent'),
        key=lambda n: all_results[n]['stats']['cumulative_reward'],
    )
    base_acts = all_results[best_base_name]['actions']
    x, w = np.arange(7), 0.35
    ax2.bar(x - w/2, np.bincount(dqn_actions, minlength=7),  w,
            label='DQN Agent', color='black', alpha=0.8)
    ax2.bar(x + w/2, np.bincount(base_acts, minlength=7), w,
            label=best_base_name, color='steelblue', alpha=0.8)
    ax2.set_xticks(x)
    ax2.set_xticklabels([action_labels[i] for i in range(7)], rotation=25, ha='right', fontsize=8)
    ax2.set_title(f'Action Distribution: DQN vs {best_base_name}', fontweight='bold')
    ax2.set_ylabel('Count'); ax2.legend(fontsize=9)

    # 3. Q-value heatmap over episode
    ax3 = fig.add_subplot(gs[1, :])
    im = ax3.imshow(dqn_q_values.T, aspect='auto', cmap='RdYlGn', interpolation='nearest')
    ax3.set_yticks(range(7))
    ax3.set_yticklabels([action_labels[i] for i in range(7)], fontsize=8)
    ax3.set_xlabel('Step')
    ax3.set_title('Q-Values Heatmap (green=high, red=low) — chosen actions marked', fontweight='bold')
    plt.colorbar(im, ax=ax3, shrink=0.8)
    ax3.scatter(range(len(dqn_actions)), dqn_actions, s=10, c='black', zorder=5,
                alpha=0.7, label='Chosen action')
    ax3.legend(fontsize=8, loc='upper right')

    # 4. Portfolio value with action markers
    ax4 = fig.add_subplot(gs[2, 0])
    ax4.plot(dqn_values, color='black', lw=1.5, label='DQN portfolio')
    ax4.axhline(ENV_CONFIG['initial_capital'], color='grey', lw=0.8, ls=':')
    for step, act in enumerate(dqn_actions):
        if act != 0:
            ax4.axvline(step, color=action_colors_map[act], alpha=0.4, lw=0.9)
    ax4.set_title('Portfolio Value + Action Markers\n(green=add, red=remove)', fontweight='bold')
    ax4.set_xlabel('Step'); ax4.set_ylabel('Value ($)'); ax4.legend(fontsize=8)

    # 5. Q-value confidence (max Q and Q-span)
    ax5 = fig.add_subplot(gs[2, 1])
    ax5.plot(dqn_q_values.max(axis=1),  label='Max Q-value',  color='steelblue', lw=1.2)
    ax5.plot(dqn_q_values.max(axis=1) - dqn_q_values.min(axis=1),
            label='Q-value span', color='tomato', lw=1.2, ls='--')
    ax5.axhline(0, color='black', lw=0.6, ls='--', alpha=0.4)
    ax5.set_title('Agent Confidence Over Episode', fontweight='bold')
    ax5.set_xlabel('Step'); ax5.set_ylabel('Q-value'); ax5.legend(fontsize=9)

    fig.suptitle('DQN Policy Analysis', fontsize=14, fontweight='bold', y=1.01)
    plt.show()

def plot_policy_vs_market(all_results: Dict[str, Dict], price, volatility):
    dqn_actions = all_results['DQN Agent']['actions']
    vol_median = np.median(volatility)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(15, 8), sharex=True)
    fig.suptitle('DQN Policy vs Market Conditions', fontsize=13, fontweight='bold')

    ax1.plot(volatility, color='tomato', lw=1.2, label='5-window volatility')
    ax1.axhline(vol_median, color='grey', lw=0.8, ls='--', label=f'Median ({vol_median:.5f})')
    ax1.set_ylabel('Volatility'); ax1.legend(fontsize=8); ax1.set_title('Market Volatility')

    ax2.plot(price, color='steelblue', lw=1.2, alpha=0.8, label='Price (USD/ETH)')
    for step, act in enumerate(dqn_actions):
        if act != 0:
            ax2.axvline(step, color=action_colors_map[act], alpha=0.5, lw=1.0)
    ax2.set_ylabel('Price (USD)'); ax2.set_xlabel('Step')
    ax2.set_title('Price with DQN Actions  (green=add liquidity, red=remove)')
    ax2.legend(fontsize=8)

    plt.tight_layout()
    plt.show()