from pathlib import Path
import sys
import numpy as np
import torch

PROJECT_ROOT = Path('..').resolve()
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# ── Paths ────────────────────────────────────────────────────────────────────
DATA_PATH  = '../processed_data/USDC_ETH_005_aggregated.csv'
LOG_DIR    = Path('./ppo_logs');   LOG_DIR.mkdir(exist_ok=True)
MODEL_DIR  = Path('./ppo_models'); MODEL_DIR.mkdir(exist_ok=True)

RANDOM_SEED = 42
np.random.seed(RANDOM_SEED)
torch.manual_seed(RANDOM_SEED)

# ── Environment config (shared between train & eval envs) ────────────────────
ENV_CONFIG = dict(
    initial_capital       = 10_000.0,
    max_episode_steps     = 100,       # 100 × 1-hour windows per episode
    fee_tier              = 0.0005,    # USDC/ETH 0.05% pool
    num_pools             = 1,
    volatility_penalty_coef = 0.1,
    il_weight             = 1.0,
    fee_weight            = 1.0,
    normalize_state       = True,
    transaction_cost      = 0.0005,
    min_position_size     = 100.0,
    lookback_window       = 20,
    random_start          = True,
)

# ── PPO hyperparameters ──────────────────────────────────────────────────────
PPO_CONFIG = dict(
    learning_rate = 3e-4,
    n_steps       = 128,    # steps collected per env per update
    batch_size    = 64,     # minibatch size for each gradient step
    n_epochs      = 10,     # passes over the collected rollout buffer
    gamma         = 0.99,   # discount factor
    gae_lambda    = 0.95,   # GAE lambda for advantage estimation
    clip_range    = 0.2,    # PPO clipping epsilon
    ent_coef      = 0.01,   # entropy bonus — encourages exploration
    vf_coef       = 0.5,    # value-function loss coefficient
    max_grad_norm = 0.5,    # gradient clipping
    verbose       = 1,
    seed          = RANDOM_SEED,
)

TOTAL_TIMESTEPS = 100_000   # increase for production runs

ACTION_LABELS = {
    0: 'Hold',
    1: 'Add 10%',
    2: 'Add 20%',
    3: 'Add 33%',
    4: 'Remove 25%',
    5: 'Remove 50%',
    6: 'Remove 100%',
}

STATE_FEATURE_NAMES = [
    'reserve0', 'reserve1', 'reserve_ratio',
    'price', 'price_change_1', 'price_change_5', 'price_change_20',
    'volume', 'volume_ma_5', 'volume_ma_20',
    'volatility_5', 'volatility_20',
    # C++ engineered features (Table 3.1)
    'rolling_volatility ×100', 'trade_flow_imbalance',
    'liquidity_utilisation', 'impermanent_loss_abs ×100',
    # Agent position
    'liquidity_norm', 'position_pct', 'duration_norm', 'unrealized_pnl_norm',
    # Global
    'available_capital_norm', 'total_value_norm', 'timestep_norm', 'capital_util',
]