from gym_environment import ENV_CONFIG
from .callbacks import ExplainedVarianceCallback, RewardLoggerCallback
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from typing import Optional

plt.style.use('seaborn-v0_8-darkgrid')


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _smooth(x, w: int = 10) -> np.ndarray:
    """Simple moving average."""
    arr = np.asarray(x, dtype=float)
    if len(arr) < w:
        return arr
    return np.convolve(arr, np.ones(w) / w, mode='valid')


def _ma_ts(ts, w: int = 10):
    """Timestep array trimmed to match a MA-w smoothed series."""
    return ts[w - 1:]

# ─────────────────────────────────────────────────────────────────────────────
# Plot
# ─────────────────────────────────────────────────────────────────────────────

def plot_training_diagnostics(
    reward_logger:              RewardLoggerCallback,
    explained_variance_callback: Optional[ExplainedVarianceCallback] = None,
    action_labels:              Optional[list] = None,
    n_actions:                  int = 7,
    ma_window:                  int = 10,
    save_path:                  Optional[str] = None,
) -> None:
    """
    Render the 2 × 3 training diagnostics figure.

    Parameters
    ----------
    reward_logger               : populated RewardLoggerCallback
    explained_variance_callback : populated ExplainedVarianceCallback (optional)
    action_labels               : list of n_actions label strings
    n_actions                   : number of discrete actions (default 7)
    ma_window                   : smoothing window width  (default 10)
    save_path                   : if given, saves figure to this path
    """
    ts   = np.asarray(reward_logger.episode_timesteps)
    rwd  = np.asarray(reward_logger.episode_rewards)
    fees = np.asarray(reward_logger.episode_fees)
    il   = np.asarray(reward_logger.episode_il)
    vals = np.asarray(reward_logger.episode_values)

    if len(rwd) == 0:
        print('No episode data to plot.')
        return

    if action_labels is None:
        action_labels = [str(i) for i in range(n_actions)]

    has_ev = (
        explained_variance_callback is not None
        and len(explained_variance_callback.ev_values) > 0
    )

    fig, axes = plt.subplots(2, 3, figsize=(18, 9))
    fig.suptitle('PPO Training Diagnostics', fontsize=15, fontweight='bold', y=1.01)

    W = ma_window

    # ── [0,0]  Episode Reward ─────────────────────────────────────────────
    ax = axes[0, 0]
    ax.plot(ts, rwd, alpha=0.25, color='steelblue', linewidth=0.7, label='Raw')
    if len(rwd) >= W:
        ax.plot(_ma_ts(ts, W), _smooth(rwd, W),
                color='steelblue', linewidth=2.0, label=f'MA-{W}')
    ax.axhline(0, color='black', linewidth=0.7, linestyle='--', alpha=0.4)
    ax.set_title('Episode Reward')
    ax.set_xlabel('Timestep')
    ax.set_ylabel('Cumulative Reward')
    ax.legend(fontsize=8)

    # ── [0,1]  Fees vs IL ────────────────────────────────────────────────
    ax = axes[0, 1]
    ax.plot(ts, fees, alpha=0.25, color='green',  linewidth=0.7, label='Fees (raw)')
    ax.plot(ts, il,   alpha=0.25, color='orange', linewidth=0.7, label='IL (raw)')
    if len(fees) >= W:
        ax.plot(_ma_ts(ts, W), _smooth(fees, W),
                color='green',  linewidth=2.0, label=f'Fees MA-{W}')
        ax.plot(_ma_ts(ts, W), _smooth(il,   W),
                color='orange', linewidth=2.0, label=f'IL MA-{W}')
    ax.set_title('Fees Earned vs Impermanent Loss per Episode')
    ax.set_xlabel('Timestep')
    ax.set_ylabel('USD')
    ax.legend(fontsize=8)

    # ── [0,2]  Action Distribution (all training episodes) ───────────────
    ax = axes[0, 2]
    all_actions = []
    for ep_acts in reward_logger.episode_actions:
        all_actions.extend(ep_acts)

    if all_actions:
        counts = np.bincount(all_actions, minlength=n_actions)
        bar_colors = ['#4472C4'] + ['#70AD47'] * 3 + ['#FF0000'] * 3
        bars = ax.bar(
            range(n_actions), counts,
            color=bar_colors[:n_actions], alpha=0.85, edgecolor='white',
        )
        for bar, count in zip(bars, counts):
            if count > 0:
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    bar.get_height() + max(counts) * 0.01,
                    f'{count:,}', ha='center', va='bottom', fontsize=7,
                )
        ax.set_xticks(range(n_actions))
        ax.set_xticklabels(action_labels, rotation=30, ha='right', fontsize=8)
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(
            lambda x, _: f'{int(x):,}'))
    else:
        ax.text(0.5, 0.5, 'No action data', ha='center', va='center',
                transform=ax.transAxes, fontsize=10, color='grey')

    ax.set_title('Action Distribution (All Training Steps)')
    ax.set_xlabel('Action')
    ax.set_ylabel('Count')
    ax.grid(True, alpha=0.3, axis='y')

    # ── [1,0]  Portfolio Value ───────────────────────────────────────────
    ax = axes[1, 0]
    ax.plot(ts, vals, alpha=0.25, color='purple', linewidth=0.7, label='Raw')
    if len(vals) >= W:
        ax.plot(_ma_ts(ts, W), _smooth(vals, W),
                color='purple', linewidth=2.0, label=f'MA-{W}')
    ax.axhline(
        ENV_CONFIG['initial_capital'],
        color='black', linewidth=0.9, linestyle='--', alpha=0.6,
        label='Initial Capital',
    )
    ax.set_title('Final Portfolio Value per Episode')
    ax.set_xlabel('Timestep')
    ax.set_ylabel('Value ($)')
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(
        lambda x, _: f'${x:,.0f}'))
    ax.legend(fontsize=8)

    # ── [1,1]  Fee / IL Ratio ────────────────────────────────────────────
    ax = axes[1, 1]
    ratio = fees / (il + 1e-8)
    ax.plot(ts, ratio, alpha=0.25, color='teal', linewidth=0.7, label='Raw')
    if len(ratio) >= W:
        ax.plot(_ma_ts(ts, W), _smooth(ratio, W),
                color='teal', linewidth=2.0, label=f'MA-{W}')
    ax.axhline(1.0, color='red', linewidth=0.9, linestyle='--', alpha=0.6,
               label='Break-even (Fee = IL)')
    ax.set_title('Fee / IL Ratio  (>1 = fees exceed losses)')
    ax.set_xlabel('Timestep')
    ax.set_ylabel('Ratio')
    ax.legend(fontsize=8)

    # ── [1,2]  Explained Variance ────────────────────────────────────────
    ax = axes[1, 2]
    if has_ev:
        ev_ts  = np.asarray(explained_variance_callback.ev_timesteps)
        ev_val = np.asarray(explained_variance_callback.ev_values)

        ax.plot(ev_ts, ev_val, alpha=0.25, color='crimson',
                linewidth=0.7, label='Raw')
        if len(ev_val) >= W:
            ax.plot(_ma_ts(ev_ts, W), _smooth(ev_val, W),
                    color='crimson', linewidth=2.0, label=f'MA-{W}')

        ax.axhline(0.0, color='black', linewidth=0.7,
                   linestyle='--', alpha=0.4, label='No better than mean')
        ax.axhline(0.5, color='green', linewidth=0.8,
                   linestyle=':', alpha=0.6, label='Moderate (0.5)')
        ax.axhline(1.0, color='blue',  linewidth=0.7,
                   linestyle=':', alpha=0.4, label='Perfect (1.0)')
        ax.set_ylim(-0.25, 1.08)

        final_ev = float(ev_val[-1])
        ax.annotate(
            f'Final: {final_ev:.3f}',
            xy=(ev_ts[-1], final_ev),
            xytext=(-70, 14), textcoords='offset points',
            fontsize=8, color='crimson',
            arrowprops=dict(arrowstyle='->', color='crimson', lw=1.0),
        )
        print(final_ev)
        ax.legend(fontsize=8)
    else:
        ax.text(
            0.5, 0.5,
            'ExplainedVarianceCallback\nnot supplied or not yet populated',
            ha='center', va='center', transform=ax.transAxes,
            fontsize=9, color='grey',
        )

    ax.set_title('Value Function — Explained Variance')
    ax.set_xlabel('Timestep')
    ax.set_ylabel('Explained Variance')

    # ── Finalise ──────────────────────────────────────────────────────────
    for ax in axes.flat:
        ax.grid(True, alpha=0.3)

    plt.tight_layout()

    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches='tight')
        print(f'Training diagnostics saved → {save_path}')

    plt.show()
