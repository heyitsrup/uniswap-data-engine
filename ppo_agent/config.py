from pathlib import Path

from gym_environment import RANDOM_SEED

ACTION_LABELS = {
    0: 'Hold',
    1: 'Add 10%',
    2: 'Add 20%',
    3: 'Add 33%',
    4: 'Remove 25%',
    5: 'Remove 50%',
    6: 'Remove 100%',
}

# ── Paths ────────────────────────────────────────────────────────────────────
DATA_PATH  = '../processed_data/USDC_ETH_005_aggregated.csv'
LOG_DIR    = Path('./ppo_logs');   LOG_DIR.mkdir(exist_ok=True)
MODEL_DIR  = Path('./ppo_models'); MODEL_DIR.mkdir(exist_ok=True)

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