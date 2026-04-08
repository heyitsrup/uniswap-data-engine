"""
environment.py — Gymnasium / SB3-PPO-compatible environment for
Uniswap V3 AMM liquidity provision.

Action space: Discrete(7) — natively supported by SB3 PPO.
  0 = Hold
  1 = Add 10% of available capital
  2 = Add 20% of available capital
  3 = Add 33% of available capital
  4 = Remove 25% of position
  5 = Remove 50% of position
  6 = Remove 100% of position

Observation space: Box(float32, shape=(24,))
  12 market features (normalised z-score)
   4 engineered features from C++ engine (Table 3.1)
   4 agent position features
   4 global portfolio features

Reward: (fee_weight × fees_earned − il_weight × il_delta) / initial_capital
        − invalid_action_penalty
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import gymnasium as gym
from gymnasium import spaces
from typing import Dict, Tuple, Optional, List


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------


class AMMEnvironment(gym.Env):
    def __init__(
        self,
        data_path: str,
        initial_capital: float = 10_000.0,
        max_episode_steps: int = 100,
        fee_tier: float = 0.0005,
        action_type: str = "discrete",
        num_pools: int = 1,
        volatility_penalty_coef: float = 0.1,
        il_weight: float = 1.0,
        fee_weight: float = 1.0,
        normalize_state: bool = True,
        transaction_cost: float = 0.0005,
        min_position_size: float = 100.0,
        lookback_window: int = 20,
        random_start: bool = False,
        seed: Optional[int] = None,
    ):
        super().__init__()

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

        # Load and prepare data
        self._load_data(data_path)

        # Observation space
        self.state_dim = self._calculate_state_dimension()
        self.observation_space = spaces.Box(
            low=-np.inf, high=np.inf, shape=(self.state_dim,), dtype=np.float32
        )

        self.action_space = spaces.Discrete(7 * num_pools if num_pools > 1 else 7)

        # Initialise internal state
        self._reset_state_variables()

        # Compute normalisation parameters once from full dataset
        if self.normalize_state:
            self._calculate_normalization_params()

        if seed is not None:
            self.np_random, _ = gym.utils.seeding.np_random(seed)

    # -----------------------------------------------------------------------
    # Data loading
    # -----------------------------------------------------------------------

    def _load_data(self, data_path: str) -> None:
        try:
            self.data = pd.read_csv(data_path, skipinitialspace=True)
        except Exception as e:
            raise ValueError(f"Failed to load data from {data_path}: {e}")

        self.data.columns = [c.strip() for c in self.data.columns]

        required_columns = [
            "window_start",
            "window_end",
            "twap",
            "open_price",
            "close_price",
            "high_price",
            "low_price",
            "median_price",
            "log_return",
            "price_range",
            "total_volume_token0",
            "total_volume_token1",
            "buy_volume_token0",
            "sell_volume_token0",
            "num_swaps",
            "num_liquidity_events",
            "num_mints",
            "num_burns",
            "net_liquidity_token0",
            "net_liquidity_token1",
            "total_liquidity_added_token0",
            "total_liquidity_removed_token0",
            "total_liquidity_added_token1",
            "total_liquidity_removed_token1",
            "tick_range_avg",
            "current_tick",
            "current_price",
            "total_open_positions",
            "in_range_positions",
            "rolling_volatility",
            "trade_flow_imbalance",
            "liquidity_utilisation",
            "impermanent_loss",
        ]

        missing = [c for c in required_columns if c not in self.data.columns]
        if missing:
            raise ValueError(f"Missing required columns: {missing}")

        self.data = self.data.sort_values("window_start").reset_index(drop=True)
        self._calculate_derived_features()

        self.min_start_idx = self.lookback_window

        self.max_start_idx = max(
            self.min_start_idx,
            len(self.data) - self.max_episode_steps - 1,
        )

    def _calculate_derived_features(self) -> None:
        # --- Price (USD per ETH: invert the token1/token0 ratio) ---
        raw_price = self.data["close_price"].replace(0, np.nan)
        self.data["price"] = (1.0 / raw_price).ffill().bfill().fillna(0)

        raw_twap = self.data["twap"].replace(0, np.nan)
        self.data["price_twap"] = (1.0 / raw_twap).ffill().bfill().fillna(0)

        # --- Volume: token0 (USDC) used directly ---
        self.data["volume"] = self.data["total_volume_token0"]

        # --- Pool TVL: realistic fixed estimate for USDC/ETH 0.05% pool ---
        REALISTIC_TVL = 200_000_000
        self.data["total_pool_liquidity_usd"] = REALISTIC_TVL
        self.data["reserve0"] = REALISTIC_TVL / 2
        self.data["reserve1"] = REALISTIC_TVL / 2
        self.data["reserve_ratio"] = 1.0

        avg_vol = self.data["volume"].mean()
        agent_share = self.initial_capital / REALISTIC_TVL
        fee_per_step = avg_vol * self.fee_tier * agent_share
        print(f"[Fee check] Avg volume:              ${avg_vol:,.0f}")
        print(
            f"[Fee check] Agent share (${self.initial_capital:.0f} pos):  {agent_share*100:.4f}%"
        )
        print(f"[Fee check] Fee per step:            ${fee_per_step:.4f}")
        print(f"[Fee check] Est. fees/episode(100s): ${fee_per_step*100:.2f}")

        # --- Rolling price-based features ---
        price = self.data["price"]
        volume = self.data["volume"]

        self.data["price_change_1"] = price.pct_change(1)
        self.data["price_change_5"] = price.pct_change(5)
        self.data["price_change_20"] = price.pct_change(20)
        self.data["volume_ma_5"] = volume.rolling(5).mean()
        self.data["volume_ma_20"] = volume.rolling(20).mean()

        price_returns = price.pct_change()
        self.data["volatility_5"] = price_returns.rolling(5).std()
        self.data["volatility_20"] = price_returns.rolling(20).std()

        # --- Clean C++ engineered features ---
        self.data["rolling_volatility"] = self.data["rolling_volatility"].clip(lower=0)
        self.data["trade_flow_imbalance"] = self.data["trade_flow_imbalance"].clip(-1, 1)
        self.data["liquidity_utilisation"] = self.data["liquidity_utilisation"].clip(0, 1)
        self.data["impermanent_loss_abs"] = self.data["impermanent_loss"].abs()

        self.data = self.data.bfill().fillna(0)

    # -----------------------------------------------------------------------
    # State dimension
    # -----------------------------------------------------------------------

    def _calculate_state_dimension(self) -> int:
        dim_per_pool = (
            12  # market features
            + 4  # engineered features (Table 3.1)
            + 4  # agent position features
        )
        return dim_per_pool * self.num_pools + 4  # + 4 global features

    # -----------------------------------------------------------------------
    # Normalisation — computed once, applied in _get_state
    # -----------------------------------------------------------------------

    def _calculate_normalization_params(self) -> None:
        self.norm_params: Dict[str, Tuple[float, float]] = {}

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
            mean = float(self.data[col].mean())
            std = float(self.data[col].std()) + 1e-8
            self.norm_params[col] = (mean, std)

    def _normalise(self, col: str, value: float) -> float:
        if (
            not self.normalize_state
            or not hasattr(self, "norm_params")
            or col not in self.norm_params
        ):
            return value
        mean, std = self.norm_params[col]
        return (value - mean) / std

    # -----------------------------------------------------------------------
    # Internal state reset
    # -----------------------------------------------------------------------

    def _reset_state_variables(self) -> None:
        self.current_step = 0
        self.episode_start_idx = getattr(self, "min_start_idx", 0)
        self.available_capital = self.initial_capital
        self.total_fees_earned = 0.0
        self.total_il_incurred = 0.0
        self.total_volatility_penalty = 0.0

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

        self.episode_rewards = []
        self.episode_actions = []

    # -----------------------------------------------------------------------
    # Gymnasium API
    # -----------------------------------------------------------------------

    def reset(
        self,
        seed: Optional[int] = None,
        options: Optional[Dict] = None,
    ) -> Tuple[np.ndarray, Dict]:
        # Gymnasium >=0.26: super().reset(seed=...) seeds self.np_random
        super().reset(seed=seed)

        self._reset_state_variables()

        if self.random_start:
            self.episode_start_idx = int(
                self.np_random.integers(self.min_start_idx, self.max_start_idx)
            )
        else:
            self.episode_start_idx = self.min_start_idx

        obs = self._get_state()
        info = {
            "episode_start_idx": self.episode_start_idx,
            "available_capital": self.available_capital,
            "total_value": self._calculate_total_value(),
        }
        return obs, info

    def step(self, action: int) -> Tuple[np.ndarray, float, bool, bool, Dict]:
        pool_idx, action_type, action_amount = self._parse_action(action)
        action_valid = self._execute_action(pool_idx, action_type, action_amount)

        self.current_step += 1
        current_data_idx = self.episode_start_idx + self.current_step

        fees_this_step = self._calculate_fees(current_data_idx)
        il_this_step = self._calculate_impermanent_loss(current_data_idx)
        volatility_penalty = self._calculate_volatility_penalty(current_data_idx)

        self.total_fees_earned += fees_this_step
        self.total_il_incurred += il_this_step
        self.total_volatility_penalty += volatility_penalty

        reward = self._calculate_reward(
            fees_this_step, il_this_step, volatility_penalty, action_valid
        )

        self._update_position_tracking(current_data_idx)

        terminated = self._check_termination(current_data_idx)
        truncated = self.current_step >= self.max_episode_steps

        next_state = self._get_state()

        self.episode_rewards.append(reward)
        self.episode_actions.append(action)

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

    # -----------------------------------------------------------------------
    # Action parsing & execution
    # -----------------------------------------------------------------------

    def _parse_action(self, action: int) -> Tuple[int, str, float]:
        if self.num_pools == 1:
            pool_idx = 0
            action_idx = int(action)
        else:
            pool_idx = int(action) // 7
            action_idx = int(action) % 7

        action_map = {
            0: ("hold", 0.00),
            1: ("add", 0.10),
            2: ("add", 0.20),
            3: ("add", 0.33),
            4: ("remove", 0.25),
            5: ("remove", 0.50),
            6: ("remove", 1.00),
        }
        action_type, action_amount = action_map[action_idx]
        return pool_idx, action_type, action_amount

    def _execute_action(
        self, pool_idx: int, action_type: str, action_amount: float
    ) -> bool:
        if action_type == "hold":
            return True

        current_data_idx = self.episode_start_idx + self.current_step
        current_price = float(self.data.iloc[current_data_idx]["price"])

        if action_type == "add":
            amount_to_invest = self.available_capital * action_amount

            if amount_to_invest < self.min_position_size:
                return True  # treat as hold — not enough capital, no penalty

            amount_to_invest = min(amount_to_invest, self.available_capital)
            tx_cost = amount_to_invest * self.transaction_cost
            amount_net = amount_to_invest - tx_cost

            if amount_net <= 0:
                return False

            pos = self.positions[pool_idx]
            if pos["liquidity"] == 0:
                pos["entry_price"] = current_price
                pos["entry_reserve0"] = float(
                    self.data.iloc[current_data_idx]["reserve0"]
                )
                pos["entry_reserve1"] = float(
                    self.data.iloc[current_data_idx]["reserve1"]
                )
                pos["entry_timestep"] = self.current_step
            else:
                # VWAP blended entry price
                old_liq = pos["liquidity"]
                pos["entry_price"] = (
                    pos["entry_price"] * old_liq + current_price * amount_net
                ) / (old_liq + amount_net)

            pos["liquidity"] += amount_net
            self.available_capital -= amount_to_invest
            return True

        elif action_type == "remove":
            pos = self.positions[pool_idx]
            current_liquidity = pos["liquidity"]
            amount_to_remove = current_liquidity * action_amount

            if amount_to_remove < self.min_position_size:
                if amount_to_remove >= current_liquidity * 0.99:
                    # Near-full removal — close the whole position cleanly
                    amount_to_remove = current_liquidity
                else:
                    return True  # treat as hold — removal too small, no penalty

            tx_cost = amount_to_remove * self.transaction_cost
            amount_returned = amount_to_remove - tx_cost

            pos["liquidity"] -= amount_to_remove
            self.available_capital += amount_returned

            if pos["liquidity"] < 1e-6:
                # Fully closed — reset position state
                pos["liquidity"] = 0.0
                pos["entry_price"] = 0.0
                pos["entry_timestep"] = 0
                pos["fees_accumulated"] = 0.0

            return True

        # Should never reach here
        return False

    # -----------------------------------------------------------------------
    # Reward components
    # -----------------------------------------------------------------------

    def _calculate_fees(self, data_idx: int) -> float:
        total_fees = 0.0
        row = self.data.iloc[data_idx]
        volume_usd = float(row["volume"])
        pool_liquidity_usd = float(row["total_pool_liquidity_usd"])

        for pool_idx in range(self.num_pools):
            liq = self.positions[pool_idx]["liquidity"]
            if liq > 0 and pool_liquidity_usd > 0:
                agent_share = min(liq / pool_liquidity_usd, 1.0)
                fees = volume_usd * self.fee_tier * agent_share
                self.positions[pool_idx]["fees_accumulated"] += fees
                total_fees += fees

        return total_fees

    def _calculate_impermanent_loss(self, data_idx: int) -> float:
        """
        Step-wise IL delta: only the *change* in IL from the previous step
        is charged, preventing double-counting of accumulated IL.
        """
        total_il = 0.0

        for pool_idx in range(self.num_pools):
            pos = self.positions[pool_idx]
            if pos["liquidity"] > 0:
                entry_price = pos["entry_price"]
                current_price = float(self.data.iloc[data_idx]["price"])
                prev_price = float(
                    self.data.iloc[data_idx - 1]["price"]
                    if data_idx > 0
                    else current_price
                )

                if entry_price > 0:
                    pr_now = current_price / entry_price
                    pr_prev = prev_price / entry_price
                    il_now = abs(2 * np.sqrt(pr_now) / (1 + pr_now) - 1)
                    il_prev = abs(2 * np.sqrt(pr_prev) / (1 + pr_prev) - 1)
                    il_delta = max(il_now - il_prev, 0.0)
                    total_il += il_delta * pos["liquidity"]

        return total_il

    def _calculate_volatility_penalty(self, data_idx: int) -> float:
        total_penalty = 0.0
        for pool_idx in range(self.num_pools):
            liq = self.positions[pool_idx]["liquidity"]
            if liq > 0:
                volatility = min(float(self.data.iloc[data_idx]["volatility_5"]), 0.05)
                total_penalty += self.volatility_penalty_coef * volatility * liq
        return total_penalty

    def _calculate_reward(
        self,
        fees: float,
        il: float,
        volatility_penalty: float,
        action_valid: bool,
    ) -> float:
        raw = self.fee_weight * fees - self.il_weight * il

        total_deployed = sum(
            self.positions[i]["liquidity"] for i in range(self.num_pools)
        )
        fee_efficiency = (
            fees / (total_deployed / self.initial_capital + 1e-8)
            if total_deployed > 0
            else 0.0
        )

        reward = (raw / self.initial_capital) + 0.0001 * fee_efficiency

        if not action_valid:
            reward -= 0.001

        return float(reward)

    # -----------------------------------------------------------------------
    # Portfolio value
    # -----------------------------------------------------------------------

    def _calculate_position_value(self, pool_idx: int, data_idx: int) -> float:
        pos = self.positions[pool_idx]
        if pos["liquidity"] == 0:
            return 0.0
        return max(0.0, pos["liquidity"] + pos["fees_accumulated"])

    def _calculate_total_value(self) -> float:
        current_data_idx = self.episode_start_idx + self.current_step
        total = self.available_capital
        for pool_idx in range(self.num_pools):
            total += self._calculate_position_value(pool_idx, current_data_idx)
        return total

    def _update_position_tracking(self, data_idx: int) -> None:
        pass  # duration tracked implicitly via entry_timestep

    def _check_termination(self, data_idx: int) -> bool:
        if data_idx >= len(self.data) - 1:
            return True
        if self._calculate_total_value() < self.initial_capital * 0.5:
            return True
        return False

    # -----------------------------------------------------------------------
    # State construction
    # -----------------------------------------------------------------------

    def _get_state(self) -> np.ndarray:
        current_data_idx = self.episode_start_idx + self.current_step
        state_components: List[float] = []

        market_cols = [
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

        for pool_idx in range(self.num_pools):
            row = self.data.iloc[current_data_idx]

            # 12 normalised market features
            for col in market_cols:
                state_components.append(self._normalise(col, float(row[col])))

            # 4 engineered features from the C++ engine (Table 3.1).
            # Scale ×100 to bring volatility and IL into the same order of
            # magnitude as the other normalised features (~O(1)).
            state_components.extend(
                [
                    float(row["rolling_volatility"]) * 100,  # Feature 1
                    float(row["trade_flow_imbalance"]),  # Feature 2
                    float(row["liquidity_utilisation"]),  # Feature 3
                    float(row["impermanent_loss_abs"]) * 100,  # Feature 4
                ]
            )

            # 4 agent position features
            pos = self.positions[pool_idx]
            liq = pos["liquidity"]
            unrealized_pnl = (
                self._calculate_position_value(pool_idx, current_data_idx) - liq
            )
            state_components.extend(
                [
                    liq / self.initial_capital,
                    liq
                    / self.initial_capital,  # position_pct (same scale as liquidity_norm)
                    (self.current_step - pos["entry_timestep"])
                    / max(self.max_episode_steps, 1),
                    unrealized_pnl / self.initial_capital,
                ]
            )

        # 4 global features
        total_value = self._calculate_total_value()
        capital_utilization = (
            1.0 - (self.available_capital / total_value) if total_value > 0 else 0.0
        )
        state_components.extend(
            [
                self.available_capital / self.initial_capital,
                total_value / self.initial_capital,
                self.current_step / max(self.max_episode_steps, 1),
                capital_utilization,
            ]
        )

        return np.array(state_components, dtype=np.float32)

    # -----------------------------------------------------------------------
    # Render / close
    # -----------------------------------------------------------------------

    def render(self, mode: str = "human") -> None:
        if mode == "human":
            current_data_idx = self.episode_start_idx + self.current_step
            total_value = self._calculate_total_value()
            print(f"\n{'='*60}")
            print(f"Step: {self.current_step}/{self.max_episode_steps}")
            print(f"Available Capital: ${self.available_capital:.2f}")
            print(f"Total Portfolio Value: ${total_value:.2f}")
            print(f"Return: {((total_value / self.initial_capital - 1) * 100):.2f}%")
            print(f"Cumulative Fees: ${self.total_fees_earned:.4f}")
            print(f"Cumulative IL:   ${self.total_il_incurred:.4f}")
            for pool_idx in range(self.num_pools):
                liq = self.positions[pool_idx]["liquidity"]
                if liq > 0:
                    val = self._calculate_position_value(pool_idx, current_data_idx)
                    print(f"  Pool {pool_idx}: ${liq:.2f} (Value: ${val:.2f})")
            print(f"{'='*60}\n")

    def close(self) -> None:
        pass

    # -----------------------------------------------------------------------
    # Episode statistics
    # -----------------------------------------------------------------------

    def get_episode_statistics(self) -> Dict:
        total_value = self._calculate_total_value()
        total_return = (total_value / self.initial_capital - 1) * 100

        return {
            "total_return_pct": total_return,
            "final_value": total_value,
            "total_fees_earned": self.total_fees_earned,
            "total_il_incurred": self.total_il_incurred,
            "total_volatility_penalty": self.total_volatility_penalty,
            "cumulative_reward": float(sum(self.episode_rewards)),
            "num_steps": self.current_step,
            "avg_reward_per_step": (
                float(np.mean(self.episode_rewards)) if self.episode_rewards else 0.0
            ),
            "sharpe_ratio": self._calculate_sharpe_ratio(),
            "max_drawdown": self._calculate_max_drawdown(),
        }

    def _calculate_sharpe_ratio(self) -> float:
        if len(self.episode_rewards) < 2:
            return 0.0
        returns = np.array(self.episode_rewards)
        std = np.std(returns)
        return float(np.mean(returns) / std) if std > 0 else 0.0

    def _calculate_max_drawdown(self) -> float:
        if not self.episode_rewards:
            return 0.0
        cum = np.cumsum(self.episode_rewards)
        running_max = np.maximum.accumulate(cum)
        return float(np.max(running_max - cum))

    def get_valid_actions(self) -> List[int]:
        valid = [0]  # Hold always valid
        if self.available_capital >= self.min_position_size:
            valid += [1, 2, 3]
        if any(
            self.positions[i]["liquidity"] >= self.min_position_size
            for i in range(self.num_pools)
        ):
            valid += [4, 5, 6]
        return valid