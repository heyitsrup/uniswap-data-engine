import numpy as np
import pandas as pd
import gymnasium as gym
from gymnasium import spaces
from typing import Dict, Tuple, Optional, List
import warnings


class AMMEnvironment(gym.Env):
    """
    Gymnasium environment for AMM liquidity provision simulation.

    Simulates providing liquidity to Uniswap V3 pools and learning optimal
    allocation strategies through reinforcement learning.
    """

    metadata = {"render_modes": ["human"]}

    def __init__(
        self,
        data_path: str,
        initial_capital: float = 10000.0,
        max_episode_steps: int = 1000,
        fee_tier: float = 0.003,
        action_type: str = "discrete",
        num_pools: int = 1,
        volatility_penalty_coef: float = 0.1,
        il_weight: float = 1.0,
        fee_weight: float = 1.0,
        normalize_state: bool = True,
        transaction_cost: float = 0.0,
        min_position_size: float = 100.0,
        lookback_window: int = 20,
        random_start: bool = False,
        seed: Optional[int] = None,
    ):
        """
        Initialize the AMM environment.

        Args:
            data_path: Path to CSV file with preprocessed pool data
            initial_capital: Starting capital for the agent
            max_episode_steps: Maximum steps per episode
            fee_tier: Pool fee tier (0.003 = 0.3%)
            action_type: 'discrete' or 'continuous'
            num_pools: Number of pools to track
            volatility_penalty_coef: Coefficient for volatility penalty
            il_weight: Weight for impermanent loss in reward
            fee_weight: Weight for fees in reward
            normalize_state: Whether to normalize state vector
            transaction_cost: Cost per transaction (gas approximation)
            min_position_size: Minimum position size allowed
            lookback_window: Number of past timesteps for features
            random_start: Whether to randomize episode start position
            seed: Random seed for reproducibility
        """
        super().__init__()

        # Configuration
        self.initial_capital = initial_capital
        self.max_episode_steps = max_episode_steps
        self.fee_tier = fee_tier
        self.action_type = action_type
        self.num_pools = num_pools
        self.volatility_penalty_coef = volatility_penalty_coef
        self.il_weight = il_weight
        self.fee_weight = fee_weight
        self.normalize_state = normalize_state
        self.transaction_cost = transaction_cost
        self.min_position_size = min_position_size
        self.lookback_window = lookback_window
        self.random_start = random_start

        # Set random seed
        if seed is not None:
            self.seed(seed)

        # Load data
        self._load_data(data_path)

        # Define state space dimensions
        self.state_dim = self._calculate_state_dimension()

        # Define observation space
        self.observation_space = spaces.Box(
            low=-np.inf, high=np.inf, shape=(self.state_dim,), dtype=np.float32
        )

        # Define action space
        if self.action_type == "discrete":
            # Actions: 0=hold, 1=add_25%, 2=add_50%, 3=add_100%,
            #          4=remove_25%, 5=remove_50%, 6=remove_100%
            self.action_space = spaces.Discrete(7 * num_pools if num_pools > 1 else 7)
        else:  # continuous
            # Action value in [-1, 1] for each pool
            self.action_space = spaces.Box(
                low=-1.0, high=1.0, shape=(num_pools,), dtype=np.float32
            )

        # Initialize state variables
        self._reset_state_variables()

        # Calculate normalization parameters if needed
        if self.normalize_state:
            self._calculate_normalization_params()

    def _load_data(self, data_path: str) -> None:
        """Load and validate preprocessed dataset (schema-flexible)."""
        try:
            self.data = pd.read_csv(data_path)
        except Exception as e:
            raise ValueError(f"Failed to load data from {data_path}: {e}")

        # ---- Required minimal columns only ----
        required_columns = [
            "window_start", "window_end", "total_volume_token0", "total_volume_token1",
            "volume_in_token0", "volume_out_token0", "volume_in_token1", "volume_out_token1",
            "num_swaps", "net_liquidity_token0", "net_liquidity_token1",
            "total_liquidity_added_token0", "total_liquidity_removed_token0",
            "total_liquidity_added_token1", "total_liquidity_removed_token1",
            "num_liquidity_events", "num_mints", "num_burns",
            "open_price", "close_price", "high_price", "low_price",
            "mean_price", "median_price", "price_volatility",
            "log_returns", "price_range", 
            "min_tick_lower", 
            "max_tick_upper",
            "tick_range_avg"
        ]

        # Strip whitespace from column names (C++ exporter pads headers)
        self.data.columns = [c.strip() for c in self.data.columns]

        missing = [c for c in required_columns if c not in self.data.columns]
        if missing:
            raise ValueError(f"Missing required columns: {missing}")

        self.data = self.data.sort_values("window_start").reset_index(drop=True)

        # only compute derived if missing
        self._calculate_derived_features()

        self.min_start_idx = self.lookback_window
        self.max_start_idx = len(self.data) - self.max_episode_steps - 1

        if self.max_start_idx <= self.min_start_idx:
            raise ValueError("Not enough rows for episode length")

    def _calculate_derived_features(self) -> None:
        """
        Map raw CSV columns to internal names and compute derived features.

        Unit conversion notes
        ---------------------
        The C++ exporter produces:
          - ``close_price``  : raw Uniswap V3 price in token1-per-token0 units
                               (typically ~2e-9 for ETH/USDT).  We invert it to
                               obtain a human-readable USD-per-ETH price and
                               clamp zero rows to forward-fill so downstream
                               maths never divides by zero.
          - ``total_volume_token0`` : swap volume in raw token0 units (Wei for
                               ETH, i.e. 1e18 per ETH).  We convert to USD by
                               multiplying by ``price_usd`` and dividing by 1e18.
          - ``net_liquidity_token0/1`` : net LP liquidity in raw Uniswap V3
                               liquidity units.  We convert each side to a USD
                               equivalent so ``reserve0_usd + reserve1_usd``
                               gives a denominator in the same currency as the
                               agent's capital.

        Column aliasing (strip whitespace first, then assign internal names):
          close_price              → price        (close_price * 1e12 → USD per ETH)
          total_volume_token0      → volume        ((volume_wei / 1e18) * price_usd → USD)
          |net_liquidity_token0|   → reserve0      ((abs_liq / 1e18) * price_usd → USD)
          |net_liquidity_token1|   → reserve1      (abs_liq / 1e6 → USD)
        """
        # ------------------------------------------------------------------
        # 0. Strip whitespace padding left by the C++ CSV exporter
        # ------------------------------------------------------------------
        self.data.columns = [c.strip() for c in self.data.columns]

        # ------------------------------------------------------------------
        # 1. Price: raw USDT-per-Wei ratio → USD per ETH
        #
        #    close_price is stored as token1/token0 in raw decimal units:
        #      token1 = USDT  (6  decimals → divide by 1e6  for USD)
        #      token0 = ETH   (18 decimals → divide by 1e18 for ETH)
        #
        #    price_usd = close_price * (1e18 / 1e6) = close_price * 1e12
        #
        #    Verified against implied price from volume ratio:
        #      (total_volume_token1 / 1e6) / (total_volume_token0 / 1e18)
        #    which gives ~$1952–2001 USD/ETH, matching close_price * 1e12.
        #
        #    Zero rows (windows with no swaps) are forward-filled so every
        #    row carries the last known valid price.
        # ------------------------------------------------------------------
        raw_price = self.data["close_price"].replace(0, np.nan)
        price_usd = raw_price * 1e12                   # USD per ETH
        price_usd = price_usd.ffill().bfill().fillna(0)
        self.data["price"] = price_usd

        # ------------------------------------------------------------------
        # 2. Volume: raw token0 Wei → USD
        #    volume_usd = (volume_wei / 1e18) * price_usd
        # ------------------------------------------------------------------
        raw_volume = self.data["total_volume_token0"]
        self.data["volume"] = (raw_volume / 1e18) * price_usd

        # ------------------------------------------------------------------
        # 3. Reserves and total pool liquidity
        #
        #    reserve0/reserve1: net liquidity per window (used in state)
        #    total_pool_liquidity_usd: cumulative gross pool size in USD,
        #      derived from total_liquidity_added columns which represent
        #      all LP deposits ever made (a better denominator for fee share
        #      than the net per-window change).
        # ------------------------------------------------------------------
        self.data["reserve0"] = (
            self.data["net_liquidity_token0"].abs() / 1e18 * price_usd
        )
        self.data["reserve1"] = (
            self.data["net_liquidity_token1"].abs() / 1e6
        )

        # Gross pool liquidity: token0 side (ETH) + token1 side (USDT) in USD.
        # total_liquidity_added_token0 is in Wei; token1 is in USDT raw units.
        # We take the cumulative maximum so the denominator never shrinks below
        # the largest observed pool size, giving a stable, conservative share.
        gross0_usd = (
            pd.to_numeric(self.data["total_liquidity_added_token0"], errors="coerce")
            .fillna(0) / 1e18 * price_usd
        )
        gross1_usd = (
            pd.to_numeric(self.data["total_liquidity_added_token1"], errors="coerce")
            .fillna(0) / 1e6
        )
        gross_total = (gross0_usd + gross1_usd).replace(0, np.nan)
        # Forward-fill then use cumulative max so the denominator is always
        # at least as large as the biggest pool size seen so far.
        gross_total = gross_total.ffill().bfill().fillna(1.0)
        self.data["total_pool_liquidity_usd"] = gross_total.cummax()

        # ------------------------------------------------------------------
        # 4. Rolling / momentum features
        # ------------------------------------------------------------------
        price  = self.data["price"]
        volume = self.data["volume"]

        def ensure(col, value):
            if col not in self.data.columns:
                self.data[col] = value

        ensure("price_change_1",  price.pct_change(1))
        ensure("price_change_5",  price.pct_change(5))
        ensure("price_change_20", price.pct_change(20))

        ensure("volume_ma_5",  volume.rolling(5).mean())
        ensure("volume_ma_20", volume.rolling(20).mean())

        if "volatility_5" not in self.data.columns:
            self.data["volatility_5"] = price.pct_change().rolling(5).std()

        if "volatility_20" not in self.data.columns:
            self.data["volatility_20"] = price.pct_change().rolling(20).std()

        ensure(
            "reserve_ratio",
            self.data["reserve0"] / (self.data["reserve1"] + 1e-8),
        )

        # ------------------------------------------------------------------
        # 5. Fill any NaNs introduced by rolling windows or zero-price rows
        # ------------------------------------------------------------------
        self.data = self.data.bfill().fillna(0)

    def _calculate_state_dimension(self) -> int:
        """
        Calculate the dimension of the state vector.

        Must exactly match the number of elements appended by _get_state().

        Per-pool features (from feature_cols in _get_state):
          reserve0, reserve1, reserve_ratio,
          price, price_change_1, price_change_5, price_change_20,
          volume, volume_ma_5, volume_ma_20,
          volatility_5, volatility_20                              -> 12

        Per-pool agent position features:
          liquidity, position_pct, duration, unrealized_pnl        ->  4
                                                               total 16

        Global features:
          available_capital, total_portfolio_value,
          timestep_in_episode, capital_utilization                 ->  4
        """
        dim_per_pool = (
            12  # pool market features (matches feature_cols in _get_state)
            + 4  # agent position: liquidity, position_pct, duration, unrealized_pnl
        )

        base_dim = dim_per_pool * self.num_pools

        global_features = 4  # available_capital, total_value, timestep, utilization

        return base_dim + global_features

    def _calculate_normalization_params(self) -> None:
        """Calculate mean and std for state normalization."""
        # Collect statistics from data
        self.norm_mean = {}
        self.norm_std = {}

        feature_columns = [
            "reserve0",
            "reserve1",
            "reserve_ratio",
            "price",
            "price_change_1",
            "price_change_5",
            "price_change_20",
            "volume",
            "volume_ma_5",
            "volume_ma_20",
            "volatility_5",
            "volatility_20",
        ]

        for col in feature_columns:
            self.norm_mean[col] = self.data[col].mean()
            self.norm_std[col] = self.data[col].std() + 1e-8

    def _reset_state_variables(self) -> None:
        """Reset all state tracking variables."""
        self.current_step = 0
        self.episode_start_idx = 0
        self.available_capital = self.initial_capital
        self.total_fees_earned = 0.0
        self.total_il_incurred = 0.0
        self.total_volatility_penalty = 0.0

        # Position tracking per pool
        self.positions = {
            i: {
                "liquidity": 0.0,
                "entry_price": 0.0,
                "entry_reserve0": 0.0,
                "entry_reserve1": 0.0,
                "entry_timestep": 0,
                "fees_accumulated": 0.0,
            }
            for i in range(self.num_pools)
        }

        # Episode tracking
        self.episode_rewards = []
        self.episode_actions = []

    def seed(self, seed: Optional[int] = None) -> List[int]:
        """Set random seed for reproducibility."""
        self.np_random = np.random.RandomState(seed)
        return [seed]

    def reset(
        self, seed: Optional[int] = None, options: Optional[Dict] = None
    ) -> Tuple[np.ndarray, Dict]:
        """
        Reset the environment to start a new episode.

        Returns:
            state: Initial state observation
            info: Additional information dictionary
        """
        super().reset(seed=seed)

        # Reset state variables
        self._reset_state_variables()

        # Set episode start index
        if self.random_start:
            self.episode_start_idx = self.np_random.randint(
                self.min_start_idx, self.max_start_idx
            )
        else:
            self.episode_start_idx = self.min_start_idx

        # Get initial state
        state = self._get_state()

        info = {
            "episode_start_idx": self.episode_start_idx,
            "available_capital": self.available_capital,
            "total_value": self._calculate_total_value(),
        }

        return state, info

    def step(self, action: np.ndarray) -> Tuple[np.ndarray, float, bool, bool, Dict]:
        """
        Execute one timestep in the environment.

        Args:
            action: Action to take

        Returns:
            next_state: Next state observation
            reward: Reward for this step
            terminated: Whether episode ended naturally
            truncated: Whether episode was truncated
            info: Additional information dictionary
        """
        # Parse and validate action
        pool_idx, action_type, action_amount = self._parse_action(action)

        # Execute action and track invalid actions
        action_valid = self._execute_action(pool_idx, action_type, action_amount)

        # Move to next timestep
        self.current_step += 1
        current_data_idx = self.episode_start_idx + self.current_step

        # Calculate fees earned this step
        fees_this_step = self._calculate_fees(current_data_idx)
        self.total_fees_earned += fees_this_step

        # Calculate impermanent loss for all positions
        il_this_step = self._calculate_impermanent_loss(current_data_idx)
        self.total_il_incurred += il_this_step

        # Calculate volatility penalty
        volatility_penalty = self._calculate_volatility_penalty(current_data_idx)
        self.total_volatility_penalty += volatility_penalty

        # Calculate reward
        reward = self._calculate_reward(
            fees_this_step, il_this_step, volatility_penalty, action_valid
        )

        # Update position tracking
        self._update_position_tracking(current_data_idx)

        # Check if episode is done
        terminated = self._check_termination(current_data_idx)
        truncated = self.current_step >= self.max_episode_steps

        # Get next state
        next_state = self._get_state()

        # Track episode data
        self.episode_rewards.append(reward)
        self.episode_actions.append(action)

        # Build info dictionary
        info = {
            "current_step": self.current_step,
            "available_capital": self.available_capital,
            "total_value": self._calculate_total_value(),
            "fees_earned": fees_this_step,
            "impermanent_loss": il_this_step,
            "volatility_penalty": volatility_penalty,
            "cumulative_fees": self.total_fees_earned,
            "cumulative_il": self.total_il_incurred,
            "action_valid": action_valid,
            "positions": {k: v["liquidity"] for k, v in self.positions.items()},
        }

        return next_state, reward, terminated, truncated, info

    def _parse_action(self, action: np.ndarray) -> Tuple[int, str, float]:
        """
        Parse action into pool index, action type, and amount.

        Returns:
            pool_idx: Which pool to act on
            action_type: 'hold', 'add', or 'remove'
            action_amount: Percentage of capital/liquidity
        """
        if self.action_type == "discrete":
            if self.num_pools == 1:
                pool_idx = 0
                action_idx = action
            else:
                pool_idx = action // 7
                action_idx = action % 7

            # Map discrete action to type and amount
            action_map = {
                0: ("hold", 0.0),
                1: ("add", 0.25),
                2: ("add", 0.50),
                3: ("add", 1.00),
                4: ("remove", 0.25),
                5: ("remove", 0.50),
                6: ("remove", 1.00),
            }

            action_type, action_amount = action_map[action_idx]

        else:  # continuous
            pool_idx = 0 if self.num_pools == 1 else np.argmax(np.abs(action))
            action_value = action[pool_idx] if self.num_pools > 1 else action[0]

            if action_value > 0:
                action_type = "add"
                action_amount = abs(action_value)
            elif action_value < 0:
                action_type = "remove"
                action_amount = abs(action_value)
            else:
                action_type = "hold"
                action_amount = 0.0

        return pool_idx, action_type, action_amount

    def _execute_action(
        self, pool_idx: int, action_type: str, action_amount: float
    ) -> bool:
        """
        Execute the action and update positions.

        Returns:
            action_valid: Whether the action was valid and executed
        """
        if action_type == "hold":
            return True

        current_data_idx = self.episode_start_idx + self.current_step
        current_price = self.data.iloc[current_data_idx]["price"]

        if action_type == "add":
            # Calculate amount to add
            amount_to_add = self.available_capital * action_amount

            # Check constraints
            if amount_to_add < self.min_position_size:
                return False

            if amount_to_add > self.available_capital:
                amount_to_add = self.available_capital

            # Deduct percentage transaction cost (e.g. 0.003 = 0.3%)
            tx_cost = amount_to_add * self.transaction_cost
            amount_to_add -= tx_cost

            if amount_to_add <= 0:
                return False

            # Update position
            if self.positions[pool_idx]["liquidity"] == 0:
                # New position
                self.positions[pool_idx]["entry_price"] = current_price
                self.positions[pool_idx]["entry_reserve0"] = self.data.iloc[
                    current_data_idx
                ]["reserve0"]
                self.positions[pool_idx]["entry_reserve1"] = self.data.iloc[
                    current_data_idx
                ]["reserve1"]
                self.positions[pool_idx]["entry_timestep"] = self.current_step
            else:
                # Adding to existing position - weighted average entry price
                current_liquidity = self.positions[pool_idx]["liquidity"]
                old_entry = self.positions[pool_idx]["entry_price"]
                new_entry = (
                    old_entry * current_liquidity + current_price * amount_to_add
                ) / (current_liquidity + amount_to_add)
                self.positions[pool_idx]["entry_price"] = new_entry

            self.positions[pool_idx]["liquidity"] += amount_to_add
            self.available_capital -= amount_to_add + tx_cost

            return True

        elif action_type == "remove":
            # Calculate amount to remove
            current_liquidity = self.positions[pool_idx]["liquidity"]
            amount_to_remove = current_liquidity * action_amount

            # Check constraints
            if (
                amount_to_remove < self.min_position_size
                and amount_to_remove < current_liquidity
            ):
                return False

            if amount_to_remove > current_liquidity:
                amount_to_remove = current_liquidity

            # Update position
            self.positions[pool_idx]["liquidity"] -= amount_to_remove

            # Add liquidity value back to capital (minus IL and plus fees)
            position_value = self._calculate_position_value(pool_idx, current_data_idx)
            value_returned = position_value * (
                amount_to_remove / (current_liquidity + 1e-8)
            )

            # Only deduct percentage transaction cost from value returned.
            # This prevents the agent bleeding capital on tiny/zero-value removes.
            tx_cost = value_returned * self.transaction_cost
            self.available_capital += max(value_returned - tx_cost, 0.0)

            # Reset entry if fully closed
            if self.positions[pool_idx]["liquidity"] < 1e-6:
                self.positions[pool_idx]["liquidity"] = 0.0
                self.positions[pool_idx]["entry_price"] = 0.0
                self.positions[pool_idx]["fees_accumulated"] = 0.0

            return True

        return False

    def _calculate_fees(self, data_idx: int) -> float:
        """
        Calculate fees earned at the current timestep.

        Fee model
        ---------
        All quantities are in USD (after unit conversion in
        ``_calculate_derived_features``).

          agent_share = agent_liquidity_usd / total_pool_liquidity_usd

          fees = volume_usd * fee_tier * agent_share

        ``total_pool_liquidity_usd`` is the cumulative gross pool size
        derived from total_liquidity_added columns, giving a realistic
        denominator that reflects the full pool rather than just the
        net per-window liquidity change.

        ``agent_share`` is clamped to [0, 1] as a safety guard.
        """
        total_fees = 0.0

        row = self.data.iloc[data_idx]
        volume_usd = row["volume"]
        pool_liquidity_usd = row["total_pool_liquidity_usd"]

        for pool_idx in range(self.num_pools):
            if self.positions[pool_idx]["liquidity"] > 0 and pool_liquidity_usd > 0:
                agent_share = min(
                    self.positions[pool_idx]["liquidity"] / pool_liquidity_usd,
                    1.0,
                )
                fees = volume_usd * self.fee_tier * agent_share

                self.positions[pool_idx]["fees_accumulated"] += fees
                total_fees += fees

        return total_fees

    def _calculate_impermanent_loss(self, data_idx: int) -> float:
        """Calculate impermanent loss for all positions."""
        total_il = 0.0

        for pool_idx in range(self.num_pools):
            if self.positions[pool_idx]["liquidity"] > 0:
                entry_price = self.positions[pool_idx]["entry_price"]
                current_price = self.data.iloc[data_idx]["price"]

                if entry_price > 0:
                    # IL formula: 2*sqrt(P_current/P_entry) / (1 + P_current/P_entry) - 1
                    price_ratio = current_price / entry_price
                    il_percentage = 2 * np.sqrt(price_ratio) / (1 + price_ratio) - 1

                    # Apply to position size
                    il_amount = (
                        abs(il_percentage) * self.positions[pool_idx]["liquidity"]
                    )
                    total_il += il_amount

        return total_il

    def _calculate_volatility_penalty(self, data_idx: int) -> float:
        """Calculate penalty based on volatility exposure."""
        total_penalty = 0.0

        for pool_idx in range(self.num_pools):
            if self.positions[pool_idx]["liquidity"] > 0:
                volatility = self.data.iloc[data_idx]["volatility_5"]
                position_size = self.positions[pool_idx]["liquidity"]

                penalty = self.volatility_penalty_coef * volatility * position_size
                total_penalty += penalty

        return total_penalty

    def _calculate_reward(
        self, fees: float, il: float, volatility_penalty: float, action_valid: bool
    ) -> float:
        raw = self.fee_weight * fees - self.il_weight * il - volatility_penalty

        reward = raw / self.initial_capital  # normalize

        if not action_valid:
            reward -= 0.01

        return reward

    def _calculate_position_value(self, pool_idx: int, data_idx: int) -> float:
        """Calculate current value of a position."""
        if self.positions[pool_idx]["liquidity"] == 0:
            return 0.0

        # Value = initial liquidity - IL + accumulated fees
        initial_value = self.positions[pool_idx]["liquidity"]

        # Calculate IL
        entry_price = self.positions[pool_idx]["entry_price"]
        current_price = self.data.iloc[data_idx]["price"]

        if entry_price > 0:
            price_ratio = current_price / entry_price
            il_percentage = 2 * np.sqrt(price_ratio) / (1 + price_ratio) - 1
            il_amount = abs(il_percentage) * initial_value
        else:
            il_amount = 0.0

        # Add fees
        fees = self.positions[pool_idx]["fees_accumulated"]

        position_value = initial_value - il_amount + fees

        return max(0.0, position_value)

    def _calculate_total_value(self) -> float:
        """Calculate total portfolio value."""
        total_value = self.available_capital

        current_data_idx = self.episode_start_idx + self.current_step

        for pool_idx in range(self.num_pools):
            total_value += self._calculate_position_value(pool_idx, current_data_idx)

        return total_value

    def _update_position_tracking(self, data_idx: int) -> None:
        """Update position tracking information."""
        # Update duration for all open positions
        for pool_idx in range(self.num_pools):
            if self.positions[pool_idx]["liquidity"] > 0:
                # Duration is tracked implicitly by entry_timestep
                pass

    def _check_termination(self, data_idx: int) -> bool:
        """Check if episode should terminate."""
        # Terminate if out of data
        if data_idx >= len(self.data) - 1:
            return True

        # Terminate if agent is bankrupt
        total_value = self._calculate_total_value()
        if total_value < self.min_position_size:
            return True

        return False

    def _get_state(self) -> np.ndarray:
        """Construct the state vector."""
        current_data_idx = self.episode_start_idx + self.current_step

        state_components = []

        # Per-pool features
        for pool_idx in range(self.num_pools):
            row = self.data.iloc[current_data_idx]

            # Pool state features
            reserve0 = row["reserve0"]
            reserve1 = row["reserve1"]
            reserve_ratio = row["reserve_ratio"]
            price = row["price"]
            price_change_1 = row["price_change_1"]
            price_change_5 = row["price_change_5"]
            price_change_20 = row["price_change_20"]
            volume = row["volume"]
            volume_ma_5 = row["volume_ma_5"]
            volume_ma_20 = row["volume_ma_20"]
            volatility_5 = row["volatility_5"]
            volatility_20 = row["volatility_20"]

            # Normalize if needed
            if self.normalize_state:
                reserve0 = (
                    reserve0 - self.norm_mean.get("reserve0", 0)
                ) / self.norm_std.get("reserve0", 1)
                reserve1 = (
                    reserve1 - self.norm_mean.get("reserve1", 0)
                ) / self.norm_std.get("reserve1", 1)
                reserve_ratio = (
                    reserve_ratio - self.norm_mean.get("reserve_ratio", 0)
                ) / self.norm_std.get("reserve_ratio", 1)
                price = (price - self.norm_mean.get("price", 0)) / self.norm_std.get(
                    "price", 1
                )
                volume = (volume - self.norm_mean.get("volume", 0)) / self.norm_std.get(
                    "volume", 1
                )

            # Agent position features
            liquidity = self.positions[pool_idx]["liquidity"]
            total_capital = self.initial_capital
            position_percentage = liquidity / total_capital if total_capital > 0 else 0
            duration = self.current_step - self.positions[pool_idx]["entry_timestep"]
            unrealized_pnl = (
                self._calculate_position_value(pool_idx, current_data_idx) - liquidity
            )

            feature_cols = [
                "reserve0",
                "reserve1",
                "reserve_ratio",
                "price",
                "price_change_1",
                "price_change_5",
                "price_change_20",
                "volume",
                "volume_ma_5",
                "volume_ma_20",
                "volatility_5",
                "volatility_20",
            ]

            pool_features = [row[c] for c in feature_cols]

            if self.normalize_state:
                for i, c in enumerate(feature_cols):
                    mean = self.norm_mean.get(c, 0)
                    std = self.norm_std.get(c, 1)
                    pool_features[i] = (pool_features[i] - mean) / std if std > 0 else 0

            state_components.extend(pool_features)

            # Agent position features (4 values, matching _calculate_state_dimension)
            state_components.extend([
                liquidity / self.initial_capital,   # normalised position size
                position_percentage,                # fraction of initial capital
                duration / self.max_episode_steps,  # normalised hold duration
                unrealized_pnl / self.initial_capital,  # normalised P&L
            ])

        # Global features
        total_value = self._calculate_total_value()
        capital_utilization = (
            1.0 - (self.available_capital / total_value) if total_value > 0 else 0
        )

        global_features = [
            self.available_capital / self.initial_capital,  # Normalized
            total_value / self.initial_capital,  # Normalized
            self.current_step / self.max_episode_steps,  # Normalized
            capital_utilization,
        ]

        state_components.extend(global_features)

        return np.array(state_components, dtype=np.float32)

    def render(self, mode: str = "human") -> None:
        """Render the environment state."""
        if mode == "human":
            current_data_idx = self.episode_start_idx + self.current_step
            total_value = self._calculate_total_value()

            print(f"\n{'='*60}")
            print(f"Step: {self.current_step}/{self.max_episode_steps}")
            print(f"Available Capital: ${self.available_capital:.2f}")
            print(f"Total Portfolio Value: ${total_value:.2f}")
            print(f"Return: {((total_value / self.initial_capital - 1) * 100):.2f}%")
            print(f"Cumulative Fees: ${self.total_fees_earned:.2f}")
            print(f"Cumulative IL: ${self.total_il_incurred:.2f}")
            print(f"\nPositions:")
            for pool_idx in range(self.num_pools):
                liquidity = self.positions[pool_idx]["liquidity"]
                if liquidity > 0:
                    value = self._calculate_position_value(pool_idx, current_data_idx)
                    print(f"  Pool {pool_idx}: ${liquidity:.2f} (Value: ${value:.2f})")
            print(f"{'='*60}\n")

    def close(self) -> None:
        """Clean up resources."""
        pass

    def get_episode_statistics(self) -> Dict:
        """Get statistics for the completed episode."""
        total_value = self._calculate_total_value()
        total_return = (total_value / self.initial_capital - 1) * 100

        stats = {
            "total_return_pct": total_return,
            "final_value": total_value,
            "total_fees_earned": self.total_fees_earned,
            "total_il_incurred": self.total_il_incurred,
            "total_volatility_penalty": self.total_volatility_penalty,
            "cumulative_reward": sum(self.episode_rewards),
            "num_steps": self.current_step,
            "avg_reward_per_step": (
                np.mean(self.episode_rewards) if self.episode_rewards else 0
            ),
            "sharpe_ratio": self._calculate_sharpe_ratio(),
            "max_drawdown": self._calculate_max_drawdown(),
        }

        return stats

    def _calculate_sharpe_ratio(self) -> float:
        """Calculate Sharpe ratio of episode returns."""
        if len(self.episode_rewards) < 2:
            return 0.0

        returns = np.array(self.episode_rewards)
        mean_return = np.mean(returns)
        std_return = np.std(returns)

        if std_return == 0:
            return 0.0

        sharpe = mean_return / std_return
        return sharpe

    def _calculate_max_drawdown(self) -> float:
        """Calculate maximum drawdown during episode."""
        if not self.episode_rewards:
            return 0.0

        cumulative_returns = np.cumsum(self.episode_rewards)
        running_max = np.maximum.accumulate(cumulative_returns)
        drawdown = running_max - cumulative_returns
        max_drawdown = np.max(drawdown)

        return max_drawdown
