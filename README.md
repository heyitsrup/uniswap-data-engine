# On-Chain Data Engine for Signal-Driven Liquidity Analysis in Automated Market Makers

**[[https://github.com/heyitsrup/uniswap-data-engine/blob/main/report.pdf]](Undergraduate Dissertation — Computer Science)**

Built a C++ data engine ingesting tick-level Uniswap V3 pool data via the Codex.io API, computing per-pool features across block-aligned windows. Trained a Deep Q-Network agent in a Gymnasium RL environment to dynamically allocate liquidity across pools, evaluating learned policy vs. static and equal-weight baselines.

---

## Overview

Uniswap V3 introduced *concentrated liquidity*, allowing liquidity providers (LPs) to deposit capital within a specific price tick range rather than across the entire price curve. This makes LP returns highly sensitive to when and where capital is deployed — a sequential decision-making problem well-suited to reinforcement learning.

This project builds the complete research stack from first principles:

1. **Raw data extraction** — swap and mint/burn events from the USDC/ETH 0.05% pool via the Codex.io GraphQL API
2. **C++ data engine** — compiles raw events into time-windowed, feature-engineered datasets
3. **Gymnasium environment** — a Gym-compatible simulation of the AMM with a financially grounded reward function
4. **PPO agent** — trained with Stable-Baselines3, evaluated against hold and random baselines

The dissertation's central empirical question is whether the four features computed by the C++ engine (rolling volatility, trade-flow imbalance, liquidity utilisation, and step-wise impermanent loss) provide signal beyond price and volume — tested via a feature-perturbation ablation.

---

## Project Structure

```
uniswap-data-engine/
│
├── script.py                        # Single-command pipeline runner (Steps 1–11)
│
├── extract_data/                    # Step 1: Codex.io API ingestion
│   ├── codex_client.py              # GraphQL client with rate-limit handling
│   ├── dex_data_fetcher.py          # Swap + liquidity event pagination
│   ├── bulk_extractor.py            # CSV output with deduplication
│   └── pool_config.py               # Pool address and token metadata
│
├── data_engine/                     # Step 2–3: C++17 feature engineering
│   ├── preprocess_data.cpp          # Main entry point (3-stage pipeline)
│   ├── ingestion/
│   │   └── data_loader.cpp/.h       # CSV parsing, deduplication, malformed-row handling
│   ├── engine/
│   │   ├── pool_state.cpp/.h        # Per-window pool state accumulator
│   │   ├── metrics_calculator.cpp   # TWAP, OHLCV, volume metrics
│   │   └── feature_engineer.cpp     # Derived features (Table 3.1)
│   └── aggregator/
│       ├── time_windowing.cpp       # Configurable tumbling windows
│       └── dataset_writer.cpp       # Aggregated CSV + pool summary export
│
├── gym_environment/                 # Step 4–6: Gymnasium AMM environment
│   ├── environment.py               # AMMEnvironment (24-dim obs, 7-action discrete)
│   ├── gym_config.py                # ENV_CONFIG defaults
│   └── compliance_checks.py        # Gym API conformance tests
│
└── ppo_agent/                       # Steps 7–11: PPO training and evaluation
    ├── config.py                    # Hyperparameters, paths, feature name index
    ├── callbacks.py                 # RewardLogger, TrainingProgress, ExplainedVariance
    ├── training_diagnostics.py      # Figure 5.1: training curves (2×2)
    ├── agent_evaluation.py          # 30-seed evaluation, hold/random baselines, ablation
    └── policy_inspection.py        # Action distribution and feature correlation plots
```

---

## Architecture

### Data Flow

```
Codex.io API
    │
    │  GraphQL (swap events, mint/burn events)
    ▼
extract_data/              ← Python — pagination, dedup, CSV output
    │
    │  raw_data/{pool}_swaps.csv
    │  raw_data/{pool}_liquidity.csv
    ▼
data_engine/               ← C++17 — compiled binary
    │
    │  [1] Ingest   — parse CSVs, remove duplicates, flag malformed rows
    │  [2] Aggregate — tumbling time windows → PoolMetrics per window
    │                  → compute_price_metrics (TWAP, OHLCV, log-return)
    │                  → compute_volume_metrics (buy/sell split, flow imbalance)
    │                  → compute_all_features (volatility, IL, utilisation)
    │  [3] Export   — write_aggregated_csv, write_pool_summary
    │
    │  processed_data/{pool}_aggregated.csv   (33 columns)
    ▼
gym_environment/           ← Python / Gymnasium
    │
    │  AMMEnvironment
    │    obs:    Box(float32, 24)
    │    action: Discrete(7)
    │    reward: (fee_weight × fees − il_weight × il_delta) / capital
    ▼
ppo_agent/                 ← Python / Stable-Baselines3
    │
    │  PPO(MlpPolicy, net_arch=[128,128])
    │  500k timesteps — EvalCallback every 2k steps
    ▼
Evaluation
    30-seed distribution vs. Hold + Random + C++-ablation baselines
```

---

## Environment Design

### Observation Space — `Box(float32, shape=(24,))`

| Index | Group | Feature | Notes |
|-------|-------|---------|-------|
| 0–11 | Market (z-score normalised) | `reserve0/1`, `reserve_ratio`, `price`, `price_change_{1,5,20}`, `volume`, `volume_ma_{5,20}`, `volatility_{5,20}` | Computed from Codex data in Python |
| 12–15 | **C++ engineered** (Table 3.1) | `rolling_volatility×100`, `trade_flow_imbalance`, `liquidity_utilisation`, `impermanent_loss_abs×100` | Computed by C++ engine; scaled ×100 to match O(1) magnitude |
| 16–19 | Agent position | `liquidity_norm`, `position_pct`, `duration_norm`, `unrealized_pnl_norm` | Per-pool position state |
| 20–23 | Global portfolio | `available_capital_norm`, `total_value_norm`, `timestep_norm`, `capital_util` | Episode-level context |

### Action Space — `Discrete(7)`

| Action | Type | Fraction |
|--------|------|----------|
| 0 | Hold | — |
| 1 | Add liquidity | 10% of available capital |
| 2 | Add liquidity | 20% of available capital |
| 3 | Add liquidity | 33% of available capital |
| 4 | Remove liquidity | 25% of position |
| 5 | Remove liquidity | 50% of position |
| 6 | Remove liquidity | 100% of position |

### Reward Function

```
r_t = (fee_weight × fees_t − il_weight × il_delta_t) / initial_capital
      + 0.0001 × fee_efficiency_t
      − 0.001 × [action_invalid]
```

**Impermanent loss** is charged as a *step-wise delta* — only the change in IL from the previous step — to avoid double-counting accumulated losses across timesteps. The CPAMM IL formula is used:

```
IL(r) = 2√r / (1 + r) − 1,   r = current_price / entry_price
```

Episode terminates early if portfolio value falls below 50% of initial capital.

---

## C++ Data Engine (Table 3.1 Features)

The C++ engine compiles with `-std=c++17` and processes raw event CSVs in three stages.

**Feature engineering** (`engine/feature_engineer.cpp`):

| Feature | Definition |
|---------|------------|
| `rolling_volatility` | Trailing std-dev of log-returns over a configurable lookback window |
| `trade_flow_imbalance` | `(buy_vol − sell_vol) / total_vol` ∈ [−1, 1] — signed order-flow pressure |
| `liquidity_utilisation` | `volume_usd / (pool_tvl × window_seconds)` — fee-earning intensity |
| `impermanent_loss` | Per-window IL estimate from tick data, computed incrementally |

The binary is invoked from Python (`script.py`) with configurable `window_seconds` and `volatility_lookback` arguments. Aggregation window defaults to **900 s (15 min)**; volatility lookback defaults to **24 windows (6 hours)**.

---

## PPO Agent Configuration

```python
PPO_CONFIG = dict(
    learning_rate = 3e-4,
    n_steps       = 128,     # rollout buffer length per update
    batch_size    = 64,
    n_epochs      = 10,
    gamma         = 0.99,    # discount — LP positions have multi-step payoffs
    gae_lambda    = 0.95,    # GAE-λ for variance reduction
    clip_range    = 0.2,     # PPO-Clip ε
    ent_coef      = 0.01,    # entropy regularisation
    vf_coef       = 0.5,
    max_grad_norm = 0.5,
)

policy_kwargs = dict(net_arch=[dict(pi=[128, 128], vf=[128, 128])])
TOTAL_TIMESTEPS = 500_000
```

The value-function and policy heads share no weights (separate `pi`/`vf` networks). An `EvalCallback` snapshots the best checkpoint every 2,000 steps over 3 deterministic evaluation episodes.

---

## Evaluation Protocol

Final evaluation runs **30 episodes** from distinct random start indices to produce a PnL distribution rather than a single point estimate. Four strategies are compared at each seed:

| Strategy | Description |
|----------|-------------|
| `ppo` | Best checkpoint, full 24-feature observation |
| `hold` | Deploy 100% of capital at episode start and do nothing |
| `random` | Uniform random action at each step |
| `ppo_no_cpp` | PPO with features 12–15 zeroed during inference |

The **C++ feature ablation** compares `ppo` vs `ppo_no_cpp` means against the within-strategy standard deviation: if `|Δ| > 1σ`, the four engineered features carry learnable signal.

Output figures (saved to `eval_results/`):

- `training_diagnostics.png` — episode reward, explained variance, fee/IL decomposition, portfolio value
- `strategy_comparison.png` — box plots of 30-seed PnL distributions
- `episode_metrics.png` — per-step breakdown for the median-PnL representative episode
- `policy_inspection.png` — action distribution and feature-action correlation heatmap

---

## Setup & Reproduction

**Prerequisites:** Python 3.11+, `g++` (C++17), Codex.io API key.

```bash
# 1. Install Python dependencies
pip install -r requirements.txt

# 2. Set API key
echo "CODEX_API_KEY=your_key_here" > .env

# 3. Run the full pipeline (extraction → training → evaluation)
python script.py
```

The pipeline prints progress through 11 labelled steps. The C++ binary is compiled automatically on first run if the `data_engine/data_engine` binary is absent.

**To run stages independently:**

```python
# Extraction only
from extract_data import CodexClient, DEXDataFetcher, BulkExtractor
...

# Preprocessing only (assumes raw CSVs exist)
python script.py  # comment out run_extraction() in main()

# Environment sanity check
from gym_environment import AMMEnvironment, compliance_checks, ENV_CONFIG
env = AMMEnvironment(data_path="processed_data/USDC_ETH_005_aggregated.csv", **ENV_CONFIG)
compliance_checks(env)
```

**Data scope (default):** USDC/ETH 0.05% pool, 1 March – 31 March 2026 (Unix timestamps `1772323200`–`1774911600`), 15-minute windows.

---

## Key Design Decisions

**Why C++ for feature engineering?** The feature computation involves iterating over potentially hundreds of thousands of raw swap events per pool. Python/pandas is adequate at dissertation scale but the C++ engine makes the pipeline trivially parallelisable per pool and serves as a demonstration of cross-language systems design — the binary is invoked as a subprocess with clearly defined I/O contracts.

**Why step-wise IL delta rather than cumulative IL?** Charging the full accumulated IL at each step would make the reward non-stationary with respect to the agent's position age, penalising the agent twice for losses already reflected in earlier rewards. The delta formulation keeps the reward signal Markovian.

**Why Discrete(7) rather than a continuous action space?** Gas costs on Ethereum mean that rebalancing with arbitrary precision is not realistic — LPs in practice choose from a small menu of round-number adjustments. The discrete space also avoids the sample-efficiency challenges of continuous PPO (e.g. SAC would be the natural alternative) at the cost of some action granularity.

**Why GAE-λ = 0.95?** LP fee rewards are sparse and multi-step — a position opened at step *t* earns fees at steps *t+1, t+2, …* until removal. High λ preserves credit across the episode horizon at the cost of slightly higher variance in advantage estimates, which the entropy bonus partially compensates.

---

## Limitations & Future Work

- **Single pool, single month.** The environment is trained and evaluated on the same USDC/ETH pool. Generalisation across pools and market regimes (bull/bear/sideways) is untested.
- **Simplified IL model.** The CPAMM IL formula assumes a full-range position. Uniswap V3 concentrated positions have a more complex, tick-dependent IL profile; incorporating the V3-specific formula would improve reward fidelity.
- **No gas costs.** Transaction costs are modelled as a fixed 5 bps fee; real Ethereum gas costs are stochastic and can dominate for small positions.
- **Fixed tick range.** The agent does not choose *where* to concentrate liquidity, only *how much* capital to deploy. Extending the action space to include tick range selection is the most direct path to a complete V3 LP agent.

---

## Dependencies

| Package | Version | Role |
|---------|---------|------|
| `stable-baselines3` | 2.7.1 | PPO implementation |
| `gymnasium` | 1.1.1 | RL environment interface |
| `torch` | 2.8.0 | Neural network backend |
| `pandas` | 2.3.3 | Data handling in environment |
| `numpy` | 2.0.2 | Numerical operations |
| `matplotlib` / `seaborn` | 3.9.4 / 0.13.2 | Evaluation visualisations |
| `python-dotenv` | 1.2.1 | API key management |

Full pinned environment: `requirements.txt`
