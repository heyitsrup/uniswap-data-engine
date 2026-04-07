import numpy as np
import pandas as pd
import gymnasium as gym
from gymnasium import spaces
from typing import Dict, Tuple, Optional, List
import random

class AMMEnvironment(gym.Env):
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
        try:
            self.data = pd.read_csv(data_path)
        except Exception as e:
            raise ValueError(f"Failed to load data from {data_path}: {e}")

        # Required columns — matches new C++ engine output schema
        required_columns = [
            # Window identity
            "window_start", "window_end",
            # Price metrics (metrics_calculator)
            "twap", "open_price", "close_price", "high_price", "low_price",
            "median_price", "log_return", "price_range",
            # Volume metrics (metrics_calculator)
            "total_volume_token0", "total_volume_token1",
            "buy_volume_token0", "sell_volume_token0",
            # Liquidity accounting
            "num_swaps", "num_liquidity_events", "num_mints", "num_burns",
            "net_liquidity_token0", "net_liquidity_token1",
            "total_liquidity_added_token0", "total_liquidity_removed_token0",
            "total_liquidity_added_token1", "total_liquidity_removed_token1",
            "tick_range_avg",
            # Pool state snapshot (pool_state)
            "current_tick", "current_price",
            "total_open_positions", "in_range_positions",
            # Engineered features (feature_engineer — Table 3.1)
            "rolling_volatility", "trade_flow_imbalance",
            "liquidity_utilisation", "impermanent_loss",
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
        self.data.columns = [c.strip() for c in self.data.columns]

        # ------------------------------------------------------------------
        # Price: close_price is token1-per-token0 (USDC-per-ETH in raw units).
        # Invert to get USD-per-ETH (human-readable price).
        # twap is used for fee calculations; close_price drives IL and state.
        # ------------------------------------------------------------------
        raw_price = self.data["close_price"].replace(0, np.nan)
        self.data["price"] = (1.0 / raw_price).ffill().bfill().fillna(0)

        # twap-based price for fee income calculation (more stable than spot)
        raw_twap = self.data["twap"].replace(0, np.nan)
        self.data["price_twap"] = (1.0 / raw_twap).ffill().bfill().fillna(0)

        # ------------------------------------------------------------------
        # Volume: total_volume_token0 is in USDC units — use directly.
        # ------------------------------------------------------------------
        self.data["volume"] = self.data["total_volume_token0"]

        # ------------------------------------------------------------------
        # Pool TVL: fixed realistic estimate for USDC/ETH 0.05% pool.
        # ~$200M is conservative for this pool historically.
        # ------------------------------------------------------------------
        REALISTIC_TVL = 200_000_000
        self.data["total_pool_liquidity_usd"] = REALISTIC_TVL
        self.data["reserve0"] = REALISTIC_TVL / 2
        self.data["reserve1"] = REALISTIC_TVL / 2
        self.data["reserve_ratio"] = 1.0  # fixed 50/50 split assumption

        # Fee sanity check
        avg_vol = self.data["volume"].mean()
        agent_share = 10000 / REALISTIC_TVL
        fee_per_step = avg_vol * 0.0005 * agent_share
        print(f"[Fee check] Avg volume:              ${avg_vol:,.0f}")
        print(f"[Fee check] Agent share ($10k pos):  {agent_share*100:.4f}%")
        print(f"[Fee check] Fee per step:            ${fee_per_step:.4f}")
        print(f"[Fee check] Est. fees/episode(100s): ${fee_per_step*100:.2f}")

        # ------------------------------------------------------------------
        # Rolling price features — derived from inverted price series.
        # These supplement the engineered features from the C++ engine.
        # ------------------------------------------------------------------
        price  = self.data["price"]
        volume = self.data["volume"]

        self.data["price_change_1"]  = price.pct_change(1)
        self.data["price_change_5"]  = price.pct_change(5)
        self.data["price_change_20"] = price.pct_change(20)
        self.data["volume_ma_5"]     = volume.rolling(5).mean()
        self.data["volume_ma_20"]    = volume.rolling(20).mean()

        # volatility_5 / volatility_20: rolling std of price returns.
        # Note: rolling_volatility from the engine is the primary volatility
        # signal used in the engineered feature state. These rolling columns
        # are kept for backward compatibility with the normalisation pipeline.
        price_returns = price.pct_change()
        self.data["volatility_5"]  = price_returns.rolling(5).std()
        self.data["volatility_20"] = price_returns.rolling(20).std()

        # ------------------------------------------------------------------
        # Engineered features from the C++ engine (Table 3.1).
        # These are already present in the CSV — just ensure they are clean.
        # ------------------------------------------------------------------
        # rolling_volatility: clip to reasonable range (handles warm-up zeros)
        self.data["rolling_volatility"] = self.data["rolling_volatility"].clip(lower=0)

        # trade_flow_imbalance: already in [-1, 1] from engine
        self.data["trade_flow_imbalance"] = self.data["trade_flow_imbalance"].clip(-1, 1)

        # liquidity_utilisation: already in [0, 1] from engine
        self.data["liquidity_utilisation"] = self.data["liquidity_utilisation"].clip(0, 1)

        # impermanent_loss: already <= 0 from engine; take absolute value
        # so the state vector has a non-negative loss magnitude signal
        self.data["impermanent_loss_abs"] = self.data["impermanent_loss"].abs()

        self.data = self.data.bfill().fillna(0)

    def _calculate_state_dimension(self) -> int:
        dim_per_pool = (
            12  # market features: reserve0/1, reserve_ratio, price, price_change×3,
                #                   volume, volume_ma×2, volatility_5
            + 4  # engineered features (Table 3.1): rolling_vol, imbalance, utilisation, IL
            + 4  # agent position: liquidity_norm, position_pct, duration, unrealized_pnl
        )

        base_dim = dim_per_pool * self.num_pools
        global_features = 4  # available_capital, total_value, timestep, utilization

        return base_dim + global_features

    def _calculate_normalization_params(self) -> None:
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

    def get_valid_actions(self) -> list:
        valid = [0]  # Hold always valid

        if self.available_capital >= self.min_position_size:
            valid += [1, 2, 3]

        has_position = any(
            self.positions[i]["liquidity"] >= self.min_position_size  # was >
            for i in range(self.num_pools)
        )
        if has_position:
            valid += [4, 5, 6]

        return valid

    def seed(self, seed: Optional[int] = None) -> List[int]:
        """Set random seed for reproducibility."""
        self.np_random = np.random.RandomState(seed)
        return [seed]

    def reset(
        self, seed: Optional[int] = None, options: Optional[Dict] = None
    ) -> Tuple[np.ndarray, Dict]:
        super().reset(seed=seed)

        # Reset state variables
        self._reset_state_variables()

        # Set episode start index
        if self.random_start:
            self.episode_start_idx = random.randint(
                self.min_start_idx, self.max_start_idx -1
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
                1: ("add", 0.1),
                2: ("add", 0.2),
                3: ("add", 0.33),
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
        if action_type == "hold":
            return True

        current_data_idx = self.episode_start_idx + self.current_step
        current_price = self.data.iloc[current_data_idx]["price"]

        if action_type == "add":
            amount_to_invest = self.available_capital * action_amount

            # Constraint check
            if amount_to_invest < self.min_position_size:
                return True  # silently treat as hold, no penalty

            amount_to_invest = min(amount_to_invest, self.available_capital)
            tx_cost = amount_to_invest * self.transaction_cost
            amount_to_add = amount_to_invest - tx_cost  # what actually enters the position

            if amount_to_add <= 0:
                return False

            # Update position tracking
            if self.positions[pool_idx]["liquidity"] == 0:
                self.positions[pool_idx]["entry_price"] = current_price
                self.positions[pool_idx]["entry_reserve0"] = self.data.iloc[current_data_idx]["reserve0"]
                self.positions[pool_idx]["entry_reserve1"] = self.data.iloc[current_data_idx]["reserve1"]
                self.positions[pool_idx]["entry_timestep"] = self.current_step
            else:
                current_liquidity = self.positions[pool_idx]["liquidity"]
                old_entry = self.positions[pool_idx]["entry_price"]
                new_entry = (old_entry * current_liquidity + current_price * amount_to_add) / \
                            (current_liquidity + amount_to_add)
                self.positions[pool_idx]["entry_price"] = new_entry

            self.positions[pool_idx]["liquidity"] += amount_to_add
            self.available_capital -= amount_to_invest  # full intended amount leaves capital
            return True

        elif action_type == "remove":
            current_liquidity = self.positions[pool_idx]["liquidity"]
            amount_to_remove = current_liquidity * action_amount

            if amount_to_remove < self.min_position_size:
                if amount_to_remove >= current_liquidity * 0.99:
                    # Close to full removal — just close the whole position
                    amount_to_remove = current_liquidity
                else:
                    return True  # treat as hold, no penalty

    def _calculate_fees(self, data_idx: int) -> float:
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
        total_il = 0.0

        for pool_idx in range(self.num_pools):
            if self.positions[pool_idx]["liquidity"] > 0:
                entry_price = self.positions[pool_idx]["entry_price"]
                current_price = self.data.iloc[data_idx]["price"]
                prev_price = self.data.iloc[data_idx - 1]["price"] if data_idx > 0 else current_price

                if entry_price > 0:
                    # IL at current price
                    pr_now  = current_price / entry_price
                    il_now  = abs(2 * np.sqrt(pr_now)  / (1 + pr_now)  - 1)

                    # IL at previous price
                    pr_prev = prev_price / entry_price
                    il_prev = abs(2 * np.sqrt(pr_prev) / (1 + pr_prev) - 1)

                    # Only charge the *change* in IL this step
                    il_delta = max(il_now - il_prev, 0.0)
                    total_il += il_delta * self.positions[pool_idx]["liquidity"]

        return total_il

    def _calculate_volatility_penalty(self, data_idx: int) -> float:
        """Calculate penalty based on volatility exposure."""
        total_penalty = 0.0

        for pool_idx in range(self.num_pools):
            if self.positions[pool_idx]["liquidity"] > 0:
                volatility = min(self.data.iloc[data_idx]["volatility_5"], 0.05) 
                position_size = self.positions[pool_idx]["liquidity"]

                penalty = self.volatility_penalty_coef * volatility * position_size
                total_penalty += penalty

        return total_penalty

    def _calculate_reward(self, fees, il, volatility_penalty, action_valid):
        raw = self.fee_weight * fees - self.il_weight * il

        total_deployed = sum(self.positions[i]["liquidity"] for i in range(self.num_pools))
        if total_deployed > 0:
            fee_efficiency = fees / (total_deployed / self.initial_capital + 1e-8)
        else:
            fee_efficiency = 0.0

        reward = (raw / self.initial_capital) + 0.0001 * fee_efficiency

        if not action_valid:
            reward -= 0.001

        return reward

    def _calculate_position_value(self, pool_idx: int, data_idx: int) -> float:
        if self.positions[pool_idx]["liquidity"] == 0:
            return 0.0
        # Position value is principal + fees (IL already penalised via reward each step)
        initial_value = self.positions[pool_idx]["liquidity"]
        fees = self.positions[pool_idx]["fees_accumulated"]
        return max(0.0, initial_value + fees)  # ✅ don't subtract IL again

    def _calculate_total_value(self) -> float:
        """Calculate total portfolio value."""
        total_value = self.available_capital

        current_data_idx = self.episode_start_idx + self.current_step

        for pool_idx in range(self.num_pools):
            total_value += self._calculate_position_value(pool_idx, current_data_idx)

        return total_value

    def _update_position_tracking(self, data_idx: int) -> None:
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
        if total_value < self.initial_capital * 0.5:  # terminate at 50% loss, not 99%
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

            # Market feature columns (12) — same as before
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

            # Engineered features (Table 3.1) — 4 values from C++ engine.
            # These are already normalised by construction:
            #   rolling_volatility:    >= 0, typically < 0.05
            #   trade_flow_imbalance:  in [-1, 1]
            #   liquidity_utilisation: in [0, 1]
            #   impermanent_loss_abs:  >= 0, typically < 0.01
            # Scale rolling_volatility and IL by ×100 to bring them into
            # a similar magnitude range as the other features.
            state_components.extend([
                row["rolling_volatility"]    * 100,   # Feature 1
                row["trade_flow_imbalance"],           # Feature 2
                row["liquidity_utilisation"],          # Feature 3
                row["impermanent_loss_abs"]  * 100,   # Feature 4
            ])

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