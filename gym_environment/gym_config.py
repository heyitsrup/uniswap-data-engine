ENV_CONFIG = dict(
    initial_capital       = 10_000.0,
    max_episode_steps     = 100,       # 200 × 1-hour windows per episode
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

RANDOM_SEED = 42