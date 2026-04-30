from gym_environment import ENV_CONFIG
from .callbacks import ExplainedVarianceCallback, RewardLoggerCallback
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from typing import Optional

plt.style.use('seaborn-v0_8-darkgrid')

# Global font sizes — applied to all figures in this module
_TITLE_SIZE  = 14
_LABEL_SIZE  = 12
_TICK_SIZE   = 11
_LEGEND_SIZE = 10
_ANNOT_SIZE  = 10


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


def _apply_common_style(ax, title: str, xlabel: str, ylabel: str) -> None:
    """Apply consistent title / axis labels at the module-wide font sizes."""
    ax.set_title(title,  fontsize=_TITLE_SIZE, fontweight='bold', pad=8)
    ax.set_xlabel(xlabel, fontsize=_LABEL_SIZE)
    ax.set_ylabel(ylabel, fontsize=_LABEL_SIZE)
    ax.tick_params(axis='both', labelsize=_TICK_SIZE)
    ax.grid(True, alpha=0.3)


# ─────────────────────────────────────────────────────────────────────────────
# Figure 5.1a — Primary diagnostics  (2 × 2)
# Panels: Episode Reward | Fees vs IL | Portfolio Value | Explained Variance
# ─────────────────────────────────────────────────────────────────────────────

def plot_training_diagnostics_primary(
    reward_logger:               RewardLoggerCallback,
    explained_variance_callback: Optional[ExplainedVarianceCallback] = None,
    ma_window:                   int = 10,
    save_path:                   Optional[str] = None,
) -> None:
    """
    Figure 5.1a — four most diagnostic training panels in a 2 x 2 layout.

    Panels
    ------
    [0,0]  Episode Reward
    [0,1]  Fees Earned vs Impermanent Loss per Episode
    [1,0]  Final Portfolio Value per Episode
    [1,1]  Value Function Explained Variance
    """
    ts   = np.asarray(reward_logger.episode_timesteps)
    rwd  = np.asarray(reward_logger.episode_rewards)
    fees = np.asarray(reward_logger.episode_fees)
    il   = np.asarray(reward_logger.episode_il)
    vals = np.asarray(reward_logger.episode_values)

    if len(rwd) == 0:
        print('No episode data to plot.')
        return

    has_ev = (
        explained_variance_callback is not None
        and len(explained_variance_callback.ev_values) > 0
    )

    W   = ma_window
    fig, axes = plt.subplots(2, 2, figsize=(16, 11))
    fig.suptitle(
        'PPO Training Diagnostics — Primary',
        fontsize=16, fontweight='bold', y=1.01,
    )

    # ── [0,0]  Episode Reward ─────────────────────────────────────────────
    ax = axes[0, 0]
    ax.plot(ts, rwd, alpha=0.25, color='steelblue', linewidth=0.8, label='Raw')
    if len(rwd) >= W:
        ax.plot(_ma_ts(ts, W), _smooth(rwd, W),
                color='steelblue', linewidth=2.2, label=f'MA-{W}')
    ax.axhline(0, color='black', linewidth=0.8, linestyle='--', alpha=0.4)
    ax.legend(fontsize=_LEGEND_SIZE)
    _apply_common_style(ax, 'Episode Reward', 'Timestep', 'Cumulative Reward')

    # ── [0,1]  Fees vs IL ────────────────────────────────────────────────
    ax = axes[0, 1]
    ax.plot(ts, fees, alpha=0.25, color='green',  linewidth=0.8, label='Fees (raw)')
    ax.plot(ts, il,   alpha=0.25, color='orange', linewidth=0.8, label='IL (raw)')
    if len(fees) >= W:
        ax.plot(_ma_ts(ts, W), _smooth(fees, W),
                color='green',  linewidth=2.2, label=f'Fees MA-{W}')
        ax.plot(_ma_ts(ts, W), _smooth(il,   W),
                color='orange', linewidth=2.2, label=f'IL MA-{W}')
    ax.legend(fontsize=_LEGEND_SIZE)
    _apply_common_style(ax,
        'Fees Earned vs Impermanent Loss per Episode', 'Timestep', 'USD')

    # ── [1,0]  Portfolio Value ───────────────────────────────────────────
    ax = axes[1, 0]
    ax.plot(ts, vals, alpha=0.25, color='purple', linewidth=0.8, label='Raw')
    if len(vals) >= W:
        ax.plot(_ma_ts(ts, W), _smooth(vals, W),
                color='purple', linewidth=2.2, label=f'MA-{W}')
    ax.axhline(
        ENV_CONFIG['initial_capital'],
        color='black', linewidth=1.0, linestyle='--', alpha=0.6,
        label='Initial Capital',
    )
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(
        lambda x, _: f'${x:,.0f}'))
    ax.legend(fontsize=_LEGEND_SIZE)
    _apply_common_style(ax, 'Final Portfolio Value per Episode',
                        'Timestep', 'Value ($)')

    # ── [1,1]  Explained Variance ────────────────────────────────────────
    ax = axes[1, 1]
    if has_ev:
        ev_ts  = np.asarray(explained_variance_callback.ev_timesteps)
        ev_val = np.asarray(explained_variance_callback.ev_values)

        ax.plot(ev_ts, ev_val, alpha=0.25, color='crimson',
                linewidth=0.8, label='Raw')
        if len(ev_val) >= W:
            ax.plot(_ma_ts(ev_ts, W), _smooth(ev_val, W),
                    color='crimson', linewidth=2.2, label=f'MA-{W}')

        ax.axhline(0.0, color='black',  linewidth=0.8, linestyle='--',
                   alpha=0.4, label='No better than mean')
        ax.axhline(0.5, color='green',  linewidth=0.9, linestyle=':',
                   alpha=0.7, label='Moderate (0.5)')
        ax.axhline(1.0, color='blue',   linewidth=0.8, linestyle=':',
                   alpha=0.5, label='Perfect (1.0)')
        ax.set_ylim(-0.30, 1.12)

        final_ev = float(ev_val[-1])
        ax.annotate(
            f'Final: {final_ev:.3f}',
            xy=(ev_ts[-1], final_ev),
            xytext=(-80, 16), textcoords='offset points',
            fontsize=_ANNOT_SIZE, color='crimson',
            arrowprops=dict(arrowstyle='->', color='crimson', lw=1.2),
        )
        print(f'Final explained variance: {final_ev:.3f}')
        ax.legend(fontsize=_LEGEND_SIZE)
    else:
        ax.text(
            0.5, 0.5,
            'ExplainedVarianceCallback\nnot supplied or not yet populated',
            ha='center', va='center', transform=ax.transAxes,
            fontsize=11, color='grey',
        )
    _apply_common_style(ax, 'Value Function — Explained Variance',
                        'Timestep', 'Explained Variance')

    plt.tight_layout()

    if save_path:
        fig.savefig(save_path, dpi=200, bbox_inches='tight')
        print(f'Figure 5.1a saved -> {save_path}')

    plt.show()


# ─────────────────────────────────────────────────────────────────────────────
# Figure 5.1b — Secondary diagnostics  (1 × 2)
# Panels: Action Distribution | Fee / IL Ratio
# ─────────────────────────────────────────────────────────────────────────────

def plot_training_diagnostics_secondary(
    reward_logger:  RewardLoggerCallback,
    action_labels:  Optional[list] = None,
    n_actions:      int = 7,
    ma_window:      int = 10,
    save_path:      Optional[str] = None,
) -> None:
    """
    Figure 5.1b — supporting training diagnostics in a 1 x 2 layout.

    Panels
    ------
    [0,0]  Action Distribution (all training steps)
    [0,1]  Fee / IL Ratio
    """
    ts   = np.asarray(reward_logger.episode_timesteps)
    fees = np.asarray(reward_logger.episode_fees)
    il   = np.asarray(reward_logger.episode_il)

    if len(fees) == 0:
        print('No episode data to plot.')
        return

    if action_labels is None:
        action_labels = [str(i) for i in range(n_actions)]

    W   = ma_window
    fig, axes = plt.subplots(1, 2, figsize=(16, 7))
    fig.suptitle(
        'PPO Training Diagnostics — Supporting',
        fontsize=16, fontweight='bold', y=1.02,
    )

    # ── [0,0]  Action Distribution ───────────────────────────────────────
    ax = axes[0]
    all_actions = []
    for ep_acts in reward_logger.episode_actions:
        all_actions.extend(ep_acts)

    if all_actions:
        counts    = np.bincount(all_actions, minlength=n_actions)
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
                    f'{count:,}', ha='center', va='bottom',
                    fontsize=_ANNOT_SIZE,
                )
        ax.set_xticks(range(n_actions))
        ax.set_xticklabels(action_labels, rotation=30, ha='right',
                           fontsize=_TICK_SIZE)
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(
            lambda x, _: f'{int(x):,}'))
    else:
        ax.text(0.5, 0.5, 'No action data', ha='center', va='center',
                transform=ax.transAxes, fontsize=12, color='grey')

    _apply_common_style(ax, 'Action Distribution (All Training Steps)',
                        'Action', 'Count')
    ax.grid(True, alpha=0.3, axis='y')

    # ── [0,1]  Fee / IL Ratio ─────────────────────────────────────────────
    ax = axes[1]
    ratio = fees / (il + 1e-8)
    ax.plot(ts, ratio, alpha=0.25, color='teal', linewidth=0.8, label='Raw')
    if len(ratio) >= W:
        ax.plot(_ma_ts(ts, W), _smooth(ratio, W),
                color='teal', linewidth=2.2, label=f'MA-{W}')
    ax.axhline(1.0, color='red', linewidth=1.0, linestyle='--', alpha=0.7,
               label='Break-even (Fee = IL)')
    ax.legend(fontsize=_LEGEND_SIZE)
    _apply_common_style(ax, 'Fee / IL Ratio  (>1 = fees exceed losses)',
                        'Timestep', 'Ratio')

    plt.tight_layout()

    if save_path:
        fig.savefig(save_path, dpi=200, bbox_inches='tight')
        print(f'Figure 5.1b saved -> {save_path}')

    plt.show()


# ─────────────────────────────────────────────────────────────────────────────
# Convenience wrapper — calls both figures in sequence
# ─────────────────────────────────────────────────────────────────────────────

def plot_training_diagnostics(
    reward_logger:               RewardLoggerCallback,
    explained_variance_callback: Optional[ExplainedVarianceCallback] = None,
    action_labels:               Optional[list] = None,
    n_actions:                   int = 7,
    ma_window:                   int = 10,
    save_path:                   Optional[str] = None,
) -> None:
    """
    Convenience wrapper that produces both diagnostic figures.

    If save_path is provided, figures are saved as:
      <save_path_stem>_primary.<ext>   (Figure 5.1a — 2x2 primary panels)
      <save_path_stem>_secondary.<ext> (Figure 5.1b — 1x2 supporting panels)

    The function signature is intentionally identical to the original
    single-figure version so that existing call sites require no changes.
    """
    if save_path:
        from pathlib import Path
        p = Path(save_path)
        path_a = str(p.with_stem(p.stem + '_primary'))
        path_b = str(p.with_stem(p.stem + '_secondary'))
    else:
        path_a = path_b = None

    plot_training_diagnostics_primary(
        reward_logger=reward_logger,
        explained_variance_callback=explained_variance_callback,
        ma_window=ma_window,
        save_path=path_a,
    )
    plot_training_diagnostics_secondary(
        reward_logger=reward_logger,
        action_labels=action_labels,
        n_actions=n_actions,
        ma_window=ma_window,
        save_path=path_b,
    )
