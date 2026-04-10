"""
agent_evaluation.py
────────────────────
Single-episode evaluation of the best saved PPO model.

Panels (2 × 3, one cell intentionally merged concept):
  [0,0] Cumulative Reward          – step-level reward accumulation
  [0,1] Portfolio Value + Actions  – value curve with action overlay
  [0,2] Fee Income vs IL per Step  – per-step breakdown
  [1,0] Capital Allocation         – deployed vs available stack
  [1,1] Net PnL (fees − IL)        – cumulative profit signal
  [1,2] Action Timeline            – colour-coded sequence
"""

from .config import MODEL_DIR, ACTION_LABELS
from stable_baselines3 import PPO
from gym_environment import AMMEnvironment, ENV_CONFIG
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.ticker as mticker
import numpy as np
from typing import Optional

plt.style.use('seaborn-v0_8-darkgrid')

# Consistent colour map used across both the overlay and the timeline
_CMAP = plt.colormaps['tab10']
_ACTION_COLORS = [_CMAP(i / max(len(ACTION_LABELS), 1)) for i in range(len(ACTION_LABELS))]


# ─────────────────────────────────────────────────────────────────────────────
# Model loader
# ─────────────────────────────────────────────────────────────────────────────

def load_best_model(model, vec_env):
    """Load the EvalCallback best checkpoint; fall back to the final model."""
    best_path = str(MODEL_DIR / 'best' / 'best_model')
    try:
        best = PPO.load(best_path, env=vec_env)
        print(f'Loaded best model from: {best_path}')
    except Exception:
        print('Best checkpoint not found — using final model for evaluation.')
        best = model
    return best


# ─────────────────────────────────────────────────────────────────────────────
# Episode runner
# ─────────────────────────────────────────────────────────────────────────────

def run_ppo_episode(
    ppo_model,
    env: AMMEnvironment,
    seed: int = 0,
    deterministic: bool = True,
) -> dict:
    """
    Run one complete deterministic episode.

    Returns
    -------
    dict with keys:
        rewards, fees, il, values, actions, capital, positions, stats
    """
    obs, _ = env.reset(seed=seed)
    done   = False
    records = dict(
        rewards=[], fees=[], il=[], values=[],
        actions=[], capital=[], positions=[],
    )

    while not done:
        action, _ = ppo_model.predict(obs, deterministic=deterministic)
        obs, reward, terminated, truncated, info = env.step(int(action))
        done = terminated or truncated

        records['rewards'].append(float(reward))
        records['fees'].append(float(info.get('fees_earned',      0.0)))
        records['il'].append(  float(info.get('impermanent_loss', 0.0)))
        records['values'].append(float(info.get('total_value',    0.0)))
        records['actions'].append(int(action))
        records['capital'].append(float(info.get('available_capital', 0.0)))
        records['positions'].append(float(info.get('positions', {}).get(0, 0.0)))

    records['stats'] = env.get_episode_statistics()
    return records


# ─────────────────────────────────────────────────────────────────────────────
# Plotting helpers
# ─────────────────────────────────────────────────────────────────────────────

def _action_legend(n: int) -> list[mpatches.Patch]:
    return [
        mpatches.Patch(facecolor=_ACTION_COLORS[i], alpha=0.6, label=ACTION_LABELS[i])
        for i in range(n)
    ]


# ─────────────────────────────────────────────────────────────────────────────
# Main plot
# ─────────────────────────────────────────────────────────────────────────────

def plot_episode_metrics(
    ppo_result: dict,
    n_actions:  int = 7,
    save_path:  Optional[str] = None,
) -> None:
    """
    Render the 2 × 3 single-episode evaluation figure.

    Parameters
    ----------
    ppo_result : output of run_ppo_episode()
    n_actions  : number of discrete actions (default 7)
    save_path  : optional path to save the figure
    """
    rewards   = np.asarray(ppo_result['rewards'])
    fees      = np.asarray(ppo_result['fees'])
    il        = np.asarray(ppo_result['il'])
    values    = np.asarray(ppo_result['values'])
    actions   = ppo_result['actions']
    capital   = np.asarray(ppo_result['capital'])
    positions = np.asarray(ppo_result['positions'])
    steps     = np.arange(len(rewards))

    fig, axes = plt.subplots(2, 3, figsize=(18, 9))
    fig.suptitle('PPO Agent — Evaluation Episode', fontsize=15, fontweight='bold', y=1.01)

    # ── [0,0]  Cumulative Reward ──────────────────────────────────────────
    ax = axes[0, 0]
    cum_reward = np.cumsum(rewards)
    ax.plot(steps, cum_reward, color='steelblue', linewidth=1.8)
    ax.axhline(0, color='black', linewidth=0.7, linestyle='--', alpha=0.4)
    ax.fill_between(steps, 0, cum_reward,
                    where=(cum_reward >= 0), alpha=0.15, color='steelblue')
    ax.fill_between(steps, 0, cum_reward,
                    where=(cum_reward <  0), alpha=0.15, color='red')
    ax.set_title('Cumulative Reward')
    ax.set_xlabel('Step')
    ax.set_ylabel('Reward')

    # ── [0,1]  Portfolio Value + Action overlay ───────────────────────────
    ax = axes[0, 1]

    # Colour-coded background: one span per step, width=1
    for step, action in enumerate(actions):
        ax.axvspan(step, step + 1,
                   color=_ACTION_COLORS[action], alpha=0.12, linewidth=0)

    # Portfolio value on top
    ax.plot(steps, values, color='purple', linewidth=2.0, zorder=3,
            label='Portfolio Value')
    ax.axhline(
        ENV_CONFIG['initial_capital'],
        color='black', linewidth=0.9, linestyle='--', alpha=0.5,
        label='Initial Capital', zorder=2,
    )

    # Combined legend: value line + action colours
    line_handle = plt.Line2D([0], [0], color='purple', linewidth=2.0,
                             label='Portfolio Value')
    ic_handle   = plt.Line2D([0], [0], color='black',  linewidth=0.9,
                             linestyle='--', alpha=0.6, label='Initial Capital')
    legend_elements = [line_handle, ic_handle] + _action_legend(n_actions)
    ax.legend(handles=legend_elements, fontsize=6.5, loc='lower right', ncol=2)

    ax.set_title('Portfolio Value & Action Decisions')
    ax.set_xlabel('Step')
    ax.set_ylabel('Value ($)')
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(
        lambda x, _: f'${x:,.0f}'))

    # ── [0,2]  Fee Income vs IL per Step ─────────────────────────────────
    ax = axes[0, 2]
    ax.plot(steps, fees, color='green',  linewidth=1.4, label='Fees')
    ax.plot(steps, il,   color='orange', linewidth=1.4, label='IL')
    ax.fill_between(steps, fees, il,
                    where=(fees >= il), alpha=0.12, color='green',
                    label='Fee surplus')
    ax.fill_between(steps, fees, il,
                    where=(fees <  il), alpha=0.12, color='orange',
                    label='IL surplus')
    ax.set_title('Fee Income vs Impermanent Loss per Step')
    ax.set_xlabel('Step')
    ax.set_ylabel('USD')
    ax.legend(fontsize=8)

    # ── [1,0]  Capital Allocation ─────────────────────────────────────────
    ax = axes[1, 0]
    ax.stackplot(
        steps,
        capital,
        positions,
        labels=['Available Capital', 'Deployed (Pool 0)'],
        colors=['#5B9BD5', '#ED7D31'],
        alpha=0.80,
    )
    ax.set_title('Capital Allocation Over Time')
    ax.set_xlabel('Step')
    ax.set_ylabel('USD')
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(
        lambda x, _: f'${x:,.0f}'))
    ax.legend(fontsize=8)

    # ── [1,1]  Net PnL (cumulative fees − IL) ────────────────────────────
    ax = axes[1, 1]
    net_pnl = np.cumsum(fees) - np.cumsum(il)
    ax.plot(steps, net_pnl, color='teal', linewidth=1.8)
    ax.axhline(0, color='black', linewidth=0.7, linestyle='--', alpha=0.4,
               label='Break-even')
    ax.fill_between(steps, 0, net_pnl,
                    where=(net_pnl >= 0), alpha=0.15, color='teal',
                    label='Profit')
    ax.fill_between(steps, 0, net_pnl,
                    where=(net_pnl <  0), alpha=0.15, color='red',
                    label='Loss')

    # Annotate final value
    final_pnl = float(net_pnl[-1])
    ax.annotate(
        f'Final: ${final_pnl:+.2f}',
        xy=(steps[-1], final_pnl),
        xytext=(-70, 14), textcoords='offset points',
        fontsize=8, color='teal',
        arrowprops=dict(arrowstyle='->', color='teal', lw=1.0),
    )

    ax.set_title('Net PnL  (Cumulative Fees − IL)')
    ax.set_xlabel('Step')
    ax.set_ylabel('USD')
    ax.legend(fontsize=8)

    # ── [1,2]  Action Timeline ────────────────────────────────────────────
    ax = axes[1, 2]
    for step, action in enumerate(actions):
        ax.axvline(step, color=_ACTION_COLORS[action], linewidth=1.0, alpha=0.75)
    ax.legend(handles=_action_legend(n_actions), fontsize=6.5,
              loc='upper right', ncol=2)
    ax.set_title('Action Timeline')
    ax.set_xlabel('Step')
    ax.set_yticks([])
    ax.grid(True, alpha=0.2, axis='x')

    # ── Finalise ──────────────────────────────────────────────────────────
    for ax in axes.flat:
        ax.grid(True, alpha=0.3)

    # Print summary stats below the figure
    stats = ppo_result.get('stats', {})
    summary = (
        f"Episode summary  |  "
        f"Total reward: {float(np.sum(rewards)):+.4f}  |  "
        f"Total fees: ${float(np.sum(fees)):.2f}  |  "
        f"Total IL: ${float(np.sum(il)):.2f}  |  "
        f"Net PnL: ${final_pnl:+.2f}  |  "
        f"Final value: ${float(values[-1]):,.2f}"
    )
    fig.text(0.5, -0.01, summary, ha='center', fontsize=9,
             style='italic', color='dimgray')

    plt.tight_layout()

    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches='tight')
        print(f'Evaluation figure saved → {save_path}')

    plt.show()
