"""
agent_evaluation.py
────────────────────
Multi-episode evaluation of the best saved PPO model with three
additional robustness checks:

  1. 30-seed PPO evaluation (replaces single-episode result with a
     distribution: mean ± std).  [Problem 3]
  2. Hold baseline and random-agent baseline computed over the same 30
     start points for a fair, apples-to-apples comparison.  [Problem 1]
  3. Feature perturbation test: zeroes the four C++ engineered features
     (indices 12–15 of the observation vector) during inference to
     assess how much signal the agent has learned from them.  [Problem 2]

Panels (2 × 3, one cell intentionally merged concept):
  [0,0] Cumulative Reward          – step-level reward accumulation
  [0,1] Portfolio Value + Actions  – value curve with action overlay
  [0,2] Fee Income vs IL per Step  – per-step breakdown
  [1,0] Capital Allocation         – deployed vs available stack
  [1,1] Net PnL (fees − IL)        – cumulative profit signal
  [1,2] Action Timeline            – colour-coded sequence
"""

from __future__ import annotations

import math
from typing import Optional

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

from stable_baselines3 import PPO

from gym_environment import AMMEnvironment, ENV_CONFIG
from .config import ACTION_LABELS, MODEL_DIR

plt.style.use("seaborn-v0_8-darkgrid")

_CMAP = plt.colormaps["tab10"]
_ACTION_COLORS = [_CMAP(i / max(len(ACTION_LABELS), 1)) for i in range(len(ACTION_LABELS))]

# Indices of the four C++ engineered features inside the observation vector.
# Layout: [12 market | 4 C++ | 4 position | 4 global]  -> indices 12..15
_CPP_FEATURE_SLICE = slice(12, 16)


# -----------------------------------------------------------------------------
# Model loader
# -----------------------------------------------------------------------------

def load_best_model(model, vec_env):
    """Load the EvalCallback best checkpoint; fall back to the final model."""
    best_path = str(MODEL_DIR / "best" / "best_model")
    try:
        best = PPO.load(best_path, env=vec_env)
        print(f"Loaded best model from: {best_path}")
    except Exception:
        print("Best checkpoint not found — using final model for evaluation.")
        best = model
    return best


# -----------------------------------------------------------------------------
# Single-episode runners
# -----------------------------------------------------------------------------

def run_ppo_episode(
    ppo_model,
    env: AMMEnvironment,
    seed: int = 0,
    deterministic: bool = True,
    zero_cpp_features: bool = False,
) -> dict:
    """
    Run one complete episode with the PPO model.

    Parameters
    ----------
    ppo_model          : trained SB3 PPO model
    env                : AMMEnvironment instance
    seed               : RNG seed passed to env.reset()
    deterministic      : whether to use the greedy policy
    zero_cpp_features  : if True, set obs[12:16] = 0 before prediction
                         (feature perturbation test — Problem 2)

    Returns
    -------
    dict with keys:
        rewards, fees, il, values, actions, capital, positions, stats,
        net_pnl  (scalar: sum(fees) - sum(il))
    """
    obs, _ = env.reset(seed=seed)
    done = False
    records = dict(
        rewards=[],
        fees=[],
        il=[],
        values=[],
        actions=[],
        capital=[],
        positions=[],
    )

    while not done:
        if zero_cpp_features:
            obs_input = obs.copy()
            obs_input[_CPP_FEATURE_SLICE] = 0.0
        else:
            obs_input = obs

        action, _ = ppo_model.predict(obs_input, deterministic=deterministic)
        obs, reward, terminated, truncated, info = env.step(int(action))
        done = terminated or truncated

        records["rewards"].append(float(reward))
        records["fees"].append(float(info.get("fees_earned", 0.0)))
        records["il"].append(float(info.get("impermanent_loss", 0.0)))
        records["values"].append(float(info.get("total_value", 0.0)))
        records["actions"].append(int(action))
        records["capital"].append(float(info.get("available_capital", 0.0)))
        records["positions"].append(float(info.get("positions", {}).get(0, 0.0)))

    records["stats"] = env.get_episode_statistics()
    records["net_pnl"] = float(sum(records["fees"])) - float(sum(records["il"]))
    return records


def _run_hold_episode(env: AMMEnvironment, seed: int) -> float:
    """
    Compute the net PnL of a 'full deployment at step 0, never rebalance'
    strategy analytically from the environment's data slice.

    No environment stepping is needed — only env.reset() to pin the start
    index so we compare against the exact same episode window.

    Hold PnL = sum(volume[i] * fee_tier * agent_share) - IL(open -> close)

    Returns
    -------
    float : net_pnl for this episode window
    """
    env.reset(seed=seed)
    start = env.episode_start_idx
    end = start + env.max_episode_steps
    data_slice = env.data.iloc[start:end]

    initial_capital = env.initial_capital
    pool_tvl = float(env.data.iloc[start]["total_pool_liquidity_usd"])
    agent_share = initial_capital / pool_tvl if pool_tvl > 0 else 0.0

    # Fee income: proportional share of each step's swap volume
    total_fees = float(
        (data_slice["volume"] * env.fee_tier * agent_share).sum()
    )

    # Impermanent loss: closed-form formula on open-to-close price ratio
    open_price = float(env.data.iloc[start]["price"])
    close_price = float(env.data.iloc[min(end, len(env.data) - 1)]["price"])

    if open_price > 0 and close_price > 0:
        pr = close_price / open_price
        il_pct = abs(2 * math.sqrt(pr) / (1 + pr) - 1)
    else:
        il_pct = 0.0

    total_il = il_pct * initial_capital
    return total_fees - total_il


def _run_random_episode(env: AMMEnvironment, seed: int) -> float:
    """
    Run one episode with a purely random policy (env.action_space.sample()).

    Returns
    -------
    float : net_pnl (sum(fees) - sum(il))
    """
    env.reset(seed=seed)
    done = False
    total_fees = 0.0
    total_il = 0.0

    while not done:
        action = env.action_space.sample()
        _, _, terminated, truncated, info = env.step(int(action))
        done = terminated or truncated
        total_fees += float(info.get("fees_earned", 0.0))
        total_il += float(info.get("impermanent_loss", 0.0))

    return total_fees - total_il


# -----------------------------------------------------------------------------
# Problem 3 + 1 + 2 — comprehensive multi-episode evaluation
# -----------------------------------------------------------------------------

def run_comprehensive_evaluation(
    ppo_model,
    env: AMMEnvironment,
    n_episodes: int = 30,
    deterministic: bool = True,
) -> dict:
    """
    Run all three robustness checks over *n_episodes* different start seeds
    and return a summary dict with statistics for each strategy.

    Strategies evaluated
    --------------------
    ppo          : PPO agent with full observation (Problem 3)
    hold         : hold-100% strategy, computed analytically (Problem 1)
    random       : random action policy (Problem 1)
    ppo_no_cpp   : PPO agent with C++ features zeroed (Problem 2)

    Returns
    -------
    dict with keys 'ppo', 'hold', 'random', 'ppo_no_cpp', each mapping to
    {'pnls': list[float], 'mean': float, 'std': float}
    """
    seeds = list(range(n_episodes))

    ppo_pnls: list[float] = []
    hold_pnls: list[float] = []
    random_pnls: list[float] = []
    no_cpp_pnls: list[float] = []

    print(f"\n{'='*60}")
    print(f"Running comprehensive evaluation over {n_episodes} episodes...")
    print(f"{'='*60}")

    for i, seed in enumerate(seeds):
        # PPO agent — full observation
        ep = run_ppo_episode(ppo_model, env, seed=seed, deterministic=deterministic)
        ppo_pnls.append(ep["net_pnl"])

        # Hold baseline (analytical, same window)
        hold_pnls.append(_run_hold_episode(env, seed=seed))

        # Random agent baseline
        random_pnls.append(_run_random_episode(env, seed=seed))

        # PPO agent — C++ features zeroed (perturbation test)
        ep_no = run_ppo_episode(
            ppo_model, env, seed=seed,
            deterministic=deterministic,
            zero_cpp_features=True,
        )
        no_cpp_pnls.append(ep_no["net_pnl"])

        if (i + 1) % 10 == 0:
            print(f"  Completed {i + 1}/{n_episodes} episodes")

    def _stats(pnls: list[float]) -> dict:
        arr = np.array(pnls)
        return {"pnls": pnls, "mean": float(arr.mean()), "std": float(arr.std())}

    results = {
        "ppo": _stats(ppo_pnls),
        "hold": _stats(hold_pnls),
        "random": _stats(random_pnls),
        "ppo_no_cpp": _stats(no_cpp_pnls),
    }

    _print_results_table(results)
    return results


def _print_results_table(results: dict) -> None:
    """Print a formatted results table to stdout."""
    print(f"\n{'='*60}")
    print("EVALUATION RESULTS")
    print(f"{'='*60}")
    print(f"{'Strategy':<32} {'Mean Net PnL':>14} {'Std':>10} {'Return %':>10}")
    print(f"{'-'*32} {'-'*14} {'-'*10} {'-'*10}")

    initial_capital = ENV_CONFIG["initial_capital"]
    rows = [
        ("PPO Agent (full features)", "ppo"),
        ("Hold (full deployment)", "hold"),
        ("Random Agent", "random"),
        ("PPO Agent (no C++ features)", "ppo_no_cpp"),
    ]
    for label, key in rows:
        m = results[key]["mean"]
        s = results[key]["std"]
        ret = (m / initial_capital) * 100
        print(f"{label:<32} ${m:>+13.2f} ±{s:>9.2f} {ret:>+9.3f}%")
    print(f"{'='*60}\n")

    # Feature perturbation delta
    ppo_mean = results["ppo"]["mean"]
    no_cpp_mean = results["ppo_no_cpp"]["mean"]
    delta = ppo_mean - no_cpp_mean
    print(
        f"C++ Feature Perturbation Effect:  "
        f"PPO ({ppo_mean:+.2f}) vs PPO-no-cpp ({no_cpp_mean:+.2f})"
        f"  => delta = {delta:+.2f}"
    )
    if abs(delta) > results["ppo"]["std"]:
        print("  => |delta| > 1 sigma: C++ features carry meaningful signal.")
    else:
        print("  => |delta| <= 1 sigma: C++ features have limited marginal impact.")
    print()


# -----------------------------------------------------------------------------
# Comparison plot (Problems 1 + 2)
# -----------------------------------------------------------------------------

def plot_comparison_results(
    results: dict,
    save_path: Optional[str] = None,
) -> None:
    """
    Render a two-panel comparison figure.

    Left  — mean ± std net PnL bar chart for all four strategies.
    Right — PnL distribution: PPO vs PPO-no-cpp (feature perturbation).
    """
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    fig.suptitle(
        "Multi-Episode Evaluation: Strategy Comparison",
        fontsize=14, fontweight="bold",
    )

    # Left: Bar chart ─────────────────────────────────────────────────────────
    ax = axes[0]
    labels = ["PPO\n(full)", "Hold", "Random", "PPO\n(no C++)"]
    keys = ["ppo", "hold", "random", "ppo_no_cpp"]
    colors = ["#2ecc71", "#3498db", "#e74c3c", "#f39c12"]

    means = [results[k]["mean"] for k in keys]
    stds = [results[k]["std"] for k in keys]

    bars = ax.bar(labels, means, color=colors, alpha=0.82, edgecolor="white", linewidth=1.2)
    ax.errorbar(
        range(len(labels)), means, yerr=stds,
        fmt="none", color="black", capsize=6, linewidth=1.5,
    )
    ax.axhline(0, color="black", linewidth=0.8, linestyle="--", alpha=0.5)

    for bar, m, s in zip(bars, means, stds):
        ypos = m + s + abs(max(means, default=1) * 0.03)
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            ypos,
            f"${m:+.2f}",
            ha="center", va="bottom", fontsize=9, fontweight="bold",
        )

    ax.set_title("Mean Net PnL ± Std  (30 episodes)")
    ax.set_ylabel("Net PnL (USD)")
    ax.yaxis.set_major_formatter(
        mticker.FuncFormatter(lambda x, _: f"${x:+,.2f}")
    )
    ax.grid(True, alpha=0.3, axis="y")

    # Right: Distribution — PPO vs PPO-no-cpp ─────────────────────────────────
    ax = axes[1]
    ppo_pnls = np.array(results["ppo"]["pnls"])
    no_cpp_pnls = np.array(results["ppo_no_cpp"]["pnls"])

    all_vals = np.concatenate([ppo_pnls, no_cpp_pnls])
    bins = np.linspace(all_vals.min() - 1, all_vals.max() + 1, 20)

    ax.hist(ppo_pnls, bins=bins, alpha=0.55, color="#2ecc71",
            label="PPO (full features)")
    ax.hist(no_cpp_pnls, bins=bins, alpha=0.55, color="#f39c12",
            label="PPO (C++ zeroed)")
    ax.axvline(ppo_pnls.mean(), color="#2ecc71", linewidth=2.0, linestyle="--",
               label=f"PPO mean: ${ppo_pnls.mean():+.2f}")
    ax.axvline(no_cpp_pnls.mean(), color="#f39c12", linewidth=2.0, linestyle="--",
               label=f"No-CPP mean: ${no_cpp_pnls.mean():+.2f}")
    ax.axvline(0, color="black", linewidth=0.8, linestyle=":", alpha=0.5)

    ax.set_title("Feature Perturbation Test\n(C++ features zeroed vs full)")
    ax.set_xlabel("Net PnL (USD)")
    ax.set_ylabel("Episode Count")
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches="tight")
        print(f"Comparison figure saved -> {save_path}")
    plt.show()


# -----------------------------------------------------------------------------
# Single-episode plot (unchanged — used for qualitative inspection)
# -----------------------------------------------------------------------------

def _action_legend(n: int) -> list[mpatches.Patch]:
    return [
        mpatches.Patch(facecolor=_ACTION_COLORS[i], alpha=0.6, label=ACTION_LABELS[i])
        for i in range(n)
    ]


def plot_episode_metrics(
    ppo_result: dict,
    n_actions: int = 7,
    save_path: Optional[str] = None,
) -> None:
    """
    Render the 2 x 3 single-episode evaluation figure.

    Parameters
    ----------
    ppo_result : output of run_ppo_episode()
    n_actions  : number of discrete actions (default 7)
    save_path  : optional path to save the figure
    """
    rewards = np.asarray(ppo_result["rewards"])
    fees = np.asarray(ppo_result["fees"])
    il = np.asarray(ppo_result["il"])
    values = np.asarray(ppo_result["values"])
    actions = ppo_result["actions"]
    capital = np.asarray(ppo_result["capital"])
    positions = np.asarray(ppo_result["positions"])
    steps = np.arange(len(rewards))

    fig, axes = plt.subplots(2, 3, figsize=(18, 9))
    fig.suptitle("PPO Agent — Evaluation Episode", fontsize=15, fontweight="bold", y=1.01)

    # [0,0] Cumulative Reward
    ax = axes[0, 0]
    cum_reward = np.cumsum(rewards)
    ax.plot(steps, cum_reward, color="steelblue", linewidth=1.8)
    ax.axhline(0, color="black", linewidth=0.7, linestyle="--", alpha=0.4)
    ax.fill_between(steps, 0, cum_reward,
                    where=(cum_reward >= 0), alpha=0.15, color="steelblue")
    ax.fill_between(steps, 0, cum_reward,
                    where=(cum_reward < 0), alpha=0.15, color="red")
    ax.set_title("Cumulative Reward")
    ax.set_xlabel("Step")
    ax.set_ylabel("Reward")

    # [0,1] Portfolio Value + Action overlay
    ax = axes[0, 1]
    for step, action in enumerate(actions):
        ax.axvspan(step, step + 1, color=_ACTION_COLORS[action], alpha=0.12, linewidth=0)
    ax.plot(steps, values, color="purple", linewidth=2.0, zorder=3, label="Portfolio Value")
    ax.axhline(
        ENV_CONFIG["initial_capital"],
        color="black", linewidth=0.9, linestyle="--", alpha=0.5,
        label="Initial Capital", zorder=2,
    )
    line_handle = plt.Line2D([0], [0], color="purple", linewidth=2.0, label="Portfolio Value")
    ic_handle = plt.Line2D([0], [0], color="black", linewidth=0.9,
                           linestyle="--", alpha=0.6, label="Initial Capital")
    legend_elements = [line_handle, ic_handle] + _action_legend(n_actions)
    ax.legend(handles=legend_elements, fontsize=6.5, loc="lower right", ncol=2)
    ax.set_title("Portfolio Value & Action Decisions")
    ax.set_xlabel("Step")
    ax.set_ylabel("Value ($)")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"${x:,.0f}"))

    # [0,2] Fee Income vs IL per Step
    ax = axes[0, 2]
    ax.plot(steps, fees, color="green", linewidth=1.4, label="Fees")
    ax.plot(steps, il, color="orange", linewidth=1.4, label="IL")
    ax.fill_between(steps, fees, il, where=(fees >= il), alpha=0.12, color="green",
                    label="Fee surplus")
    ax.fill_between(steps, fees, il, where=(fees < il), alpha=0.12, color="orange",
                    label="IL surplus")
    ax.set_title("Fee Income vs Impermanent Loss per Step")
    ax.set_xlabel("Step")
    ax.set_ylabel("USD")
    ax.legend(fontsize=8)

    # [1,0] Capital Allocation
    ax = axes[1, 0]
    ax.stackplot(
        steps, capital, positions,
        labels=["Available Capital", "Deployed (Pool 0)"],
        colors=["#5B9BD5", "#ED7D31"],
        alpha=0.80,
    )
    ax.set_title("Capital Allocation Over Time")
    ax.set_xlabel("Step")
    ax.set_ylabel("USD")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"${x:,.0f}"))
    ax.legend(fontsize=8)

    # [1,1] Net PnL (cumulative fees - IL)
    ax = axes[1, 1]
    net_pnl = np.cumsum(fees) - np.cumsum(il)
    ax.plot(steps, net_pnl, color="teal", linewidth=1.8)
    ax.axhline(0, color="black", linewidth=0.7, linestyle="--", alpha=0.4,
               label="Break-even")
    ax.fill_between(steps, 0, net_pnl, where=(net_pnl >= 0), alpha=0.15,
                    color="teal", label="Profit")
    ax.fill_between(steps, 0, net_pnl, where=(net_pnl < 0), alpha=0.15,
                    color="red", label="Loss")
    final_pnl = float(net_pnl[-1])
    ax.annotate(
        f"Final: ${final_pnl:+.2f}",
        xy=(steps[-1], final_pnl),
        xytext=(-70, 14), textcoords="offset points",
        fontsize=8, color="teal",
        arrowprops=dict(arrowstyle="->", color="teal", lw=1.0),
    )
    ax.set_title("Net PnL  (Cumulative Fees - IL)")
    ax.set_xlabel("Step")
    ax.set_ylabel("USD")
    ax.legend(fontsize=8)

    # [1,2] Action Timeline
    ax = axes[1, 2]
    for step, action in enumerate(actions):
        ax.axvline(step, color=_ACTION_COLORS[action], linewidth=1.0, alpha=0.75)
    ax.legend(handles=_action_legend(n_actions), fontsize=6.5, loc="upper right", ncol=2)
    ax.set_title("Action Timeline")
    ax.set_xlabel("Step")
    ax.set_yticks([])
    ax.grid(True, alpha=0.2, axis="x")

    for ax in axes.flat:
        ax.grid(True, alpha=0.3)

    summary = (
        f"Episode summary  |  "
        f"Total reward: {float(np.sum(rewards)):+.4f}  |  "
        f"Total fees: ${float(np.sum(fees)):.2f}  |  "
        f"Total IL: ${float(np.sum(il)):.2f}  |  "
        f"Net PnL: ${final_pnl:+.2f}  |  "
        f"Final value: ${float(values[-1]):,.2f}"
    )
    fig.text(0.5, -0.01, summary, ha="center", fontsize=9,
             style="italic", color="dimgray")

    plt.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches="tight")
        print(f"Evaluation figure saved -> {save_path}")
    plt.show()
