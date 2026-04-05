import random
import numpy as np
import torch

DATA_PATH   = "../processed_data/USDC_ETH_005_aggregated.csv"
RANDOM_SEED = 42

random.seed(RANDOM_SEED)
np.random.seed(RANDOM_SEED)
torch.manual_seed(RANDOM_SEED)
if torch.cuda.is_available():
    torch.cuda.manual_seed(RANDOM_SEED)

ENV_CONFIG = {
    'initial_capital'        : 10000.0,
    'max_episode_steps'      : 100,
    'fee_tier'               : 0.0005,   # 0.05% fee
    'action_type'            : 'discrete',
    'num_pools'              : 1,
    'volatility_penalty_coef': 0.0,
    'il_weight'              : 1.0,
    'fee_weight'             : 1.0,
    'normalize_state'        : True,
    'transaction_cost'       : 0.0005,
    'min_position_size'      : 100.0,
    'lookback_window'        : 20,
    'random_start'           : True,
    'seed'                   : RANDOM_SEED,
}

# DQN hyperparameters
DQN_CONFIG = {
    # Network architecture
    'hidden_dims'            : [128, 128],

    # Optimisation
    'learning_rate'          : 3e-4,
    'gamma'                  : 0.95,        # discount factor
    'batch_size'             : 64,
    'num_episodes'           : 1500,

    # Replay buffer
    'buffer_size'            : 10_000,
    'min_buffer_size'        : 1000,         # wait for this many transitions before training

    # Target network
    'target_update_freq'     : 10,          # hard-copy online -> target every N steps

    # Exploration
    'epsilon_start'          : 1.0,
    'epsilon_end'            : 0.05,
    'epsilon_decay_episodes' : 800,         # linear decay reaches epsilon_end here

    # Checkpointing and early stopping
    'checkpoint_dir'         : './checkpoints',
    'save_every'             : 100,
    'early_stop_patience'    : 250,         # stop if no improvement for this many episodes
}