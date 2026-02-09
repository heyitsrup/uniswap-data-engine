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
    
    metadata = {'render_modes': ['human']}
    
    def __init__(
        self,
        data_path: str,
        initial_capital: float = 10000.0,
        max_episode_steps: int = 1000,
        fee_tier: float = 0.003,
        action_type: str = 'discrete',
        num_pools: int = 1,
        volatility_penalty_coef: float = 0.1,
        il_weight: float = 1.0,
        fee_weight: float = 1.0,
        normalize_state: bool = True,
        transaction_cost: float = 0.0,
        min_position_size: float = 100.0,
        lookback_window: int = 20,
        random_start: bool = False,
        seed: Optional[int] = None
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
            low=-np.inf,
            high=np.inf,
            shape=(self.state_dim,),
            dtype=np.float32
        )
        
        # Define action space
        if self.action_type == 'discrete':
            # Actions: 0=hold, 1=add_25%, 2=add_50%, 3=add_100%, 
            #          4=remove_25%, 5=remove_50%, 6=remove_100%
            self.action_space = spaces.Discrete(7 * num_pools if num_pools > 1 else 7)
        else:  # continuous
            # Action value in [-1, 1] for each pool
            self.action_space = spaces.Box(
                low=-1.0,
                high=1.0,
                shape=(num_pools,),
                dtype=np.float32
            )
        
        # Initialize state variables
        self._reset_state_variables()
        
        # Calculate normalization parameters if needed
        if self.normalize_state:
            self._calculate_normalization_params()
    
    def _load_data(self, data_path: str) -> None:
        """Load and validate the preprocessed data."""
        try:
            self.data = pd.read_csv(data_path)
        except Exception as e:
            raise ValueError(f"Failed to load data from {data_path}: {e}")
        
        # Validate required columns
        required_columns = [
            'window_start', 'window_end', 'pool_id',
            'total_volume_token0', 'total_volume_token1',
            'close_price', 'open_price', 'high_price', 'low_price',
            'price_volatility', 'log_returns',
            'net_liquidity_token0', 'net_liquidity_token1',
            'num_swaps'
        ]
        
        missing_columns = [col for col in required_columns if col not in self.data.columns]
        if missing_columns:
            raise ValueError(f"Missing required columns: {missing_columns}")
        
        # Sort by timestamp
        self.data = self.data.sort_values('window_start').reset_index(drop=True)
        
        # Calculate derived features
        self._calculate_derived_features()
        
        # Determine valid start/end indices for episodes
        self.min_start_idx = self.lookback_window
        self.max_start_idx = len(self.data) - self.max_episode_steps - 1
        
        if self.max_start_idx <= self.min_start_idx:
            raise ValueError("Not enough data for specified episode length and lookback window")
    
    def _calculate_derived_features(self) -> None:
        """Calculate additional features from raw data."""
        # Use close_price for calculations
        price_col = 'close_price'
        
        # Price changes (if not already calculated as log_returns)
        if 'price_change_1' not in self.data.columns:
            self.data['price_change_1'] = self.data[price_col].pct_change(1)
        if 'price_change_5' not in self.data.columns:
            self.data['price_change_5'] = self.data[price_col].pct_change(5)
        if 'price_change_20' not in self.data.columns:
            self.data['price_change_20'] = self.data[price_col].pct_change(20)
        
        # Volume features (using total_volume_token0)
        volume_col = 'total_volume_token0'
        if 'volume_ma_5' not in self.data.columns:
            self.data['volume_ma_5'] = self.data[volume_col].rolling(window=5).mean()
        if 'volume_ma_20' not in self.data.columns:
            self.data['volume_ma_20'] = self.data[volume_col].rolling(window=20).mean()
        
        # Volatility features (use existing price_volatility or calculate)
        if 'volatility_5' not in self.data.columns:
            if 'price_volatility' in self.data.columns:
                self.data['volatility_5'] = self.data['price_volatility'].rolling(window=5).mean()
            else:
                self.data['volatility_5'] = self.data['price_change_1'].rolling(window=5).std()
        
        if 'volatility_20' not in self.data.columns:
            if 'price_volatility' in self.data.columns:
                self.data['volatility_20'] = self.data['price_volatility'].rolling(window=20).mean()
            else:
                self.data['volatility_20'] = self.data['price_change_1'].rolling(window=20).std()
        
        # Liquidity ratio features (using net liquidity)
        if 'liquidity_ratio' not in self.data.columns:
            self.data['liquidity_ratio'] = self.data['net_liquidity_token0'] / (self.data['net_liquidity_token1'] + 1e-8)
        
        # Reserve-like features from liquidity (for backward compatibility)
        # Treat cumulative net liquidity as proxy for reserves
        if 'reserve0' not in self.data.columns:
            self.data['reserve0'] = self.data['total_liquidity_added_token0'].cumsum()
        if 'reserve1' not in self.data.columns:
            self.data['reserve1'] = self.data['total_liquidity_added_token1'].cumsum()
        if 'reserve_ratio' not in self.data.columns:
            self.data['reserve_ratio'] = self.data['reserve0'] / (self.data['reserve1'] + 1e-8)
        
        # Add price column as alias to close_price for backward compatibility
        if 'price' not in self.data.columns:
            self.data['price'] = self.data['close_price']
        
        # Add volume column as alias to total_volume_token0 for backward compatibility
        if 'volume' not in self.data.columns:
            self.data['volume'] = self.data['total_volume_token0']
        
        # Fill NaN values
        self.data = self.data.fillna(method='bfill').fillna(0)
    
    def _calculate_state_dimension(self) -> int:
        """Calculate the dimension of the state vector."""
        dim_per_pool = (
            2 +   # reserve0, reserve1
            1 +   # reserve_ratio
            1 +   # current price
            3 +   # price_change_1, price_change_5, price_change_20
            3 +   # volume, volume_ma_5, volume_ma_20
            2 +   # volatility_5, volatility_20
            4 +   # agent position: liquidity, percentage, duration, unrealized_pnl
            1     # fee_tier
        )
        
        base_dim = dim_per_pool * self.num_pools
        
        # Add global features
        global_features = (
            1 +   # available_capital
            1 +   # total_portfolio_value
            1 +   # timestep_in_episode
            1     # capital_utilization
        )
        
        return base_dim + global_features
    
    def _calculate_normalization_params(self) -> None:
        """Calculate mean and std for state normalization."""
        # Collect statistics from data
        self.norm_mean = {}
        self.norm_std = {}
        
        feature_columns = [
            'reserve0', 'reserve1', 'reserve_ratio', 'price',
            'price_change_1', 'price_change_5', 'price_change_20',
            'volume', 'volume_ma_5', 'volume_ma_20',
            'volatility_5', 'volatility_20'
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
                'liquidity': 0.0,
                'entry_price': 0.0,
                'entry_reserve0': 0.0,
                'entry_reserve1': 0.0,
                'entry_timestep': 0,
                'fees_accumulated': 0.0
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
        self, 
        seed: Optional[int] = None,
        options: Optional[Dict] = None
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
                self.min_start_idx, 
                self.max_start_idx
            )
        else:
            self.episode_start_idx = self.min_start_idx
        
        # Get initial state
        state = self._get_state()
        
        info = {
            'episode_start_idx': self.episode_start_idx,
            'available_capital': self.available_capital,
            'total_value': self._calculate_total_value()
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
            fees_this_step, 
            il_this_step, 
            volatility_penalty,
            action_valid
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
            'current_step': self.current_step,
            'available_capital': self.available_capital,
            'total_value': self._calculate_total_value(),
            'fees_earned': fees_this_step,
            'impermanent_loss': il_this_step,
            'volatility_penalty': volatility_penalty,
            'cumulative_fees': self.total_fees_earned,
            'cumulative_il': self.total_il_incurred,
            'action_valid': action_valid,
            'positions': {k: v['liquidity'] for k, v in self.positions.items()}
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
        if self.action_type == 'discrete':
            if self.num_pools == 1:
                pool_idx = 0
                action_idx = action
            else:
                pool_idx = action // 7
                action_idx = action % 7
            
            # Map discrete action to type and amount
            action_map = {
                0: ('hold', 0.0),
                1: ('add', 0.25),
                2: ('add', 0.50),
                3: ('add', 1.00),
                4: ('remove', 0.25),
                5: ('remove', 0.50),
                6: ('remove', 1.00)
            }
            
            action_type, action_amount = action_map[action_idx]
            
        else:  # continuous
            pool_idx = 0 if self.num_pools == 1 else np.argmax(np.abs(action))
            action_value = action[pool_idx] if self.num_pools > 1 else action[0]
            
            if action_value > 0:
                action_type = 'add'
                action_amount = abs(action_value)
            elif action_value < 0:
                action_type = 'remove'
                action_amount = abs(action_value)
            else:
                action_type = 'hold'
                action_amount = 0.0
        
        return pool_idx, action_type, action_amount
    
    def _execute_action(self, pool_idx: int, action_type: str, action_amount: float) -> bool:
        """
        Execute the action and update positions.
        
        Returns:
            action_valid: Whether the action was valid and executed
        """
        if action_type == 'hold':
            return True
        
        current_data_idx = self.episode_start_idx + self.current_step
        current_price = self.data.iloc[current_data_idx]['price']
        
        if action_type == 'add':
            # Calculate amount to add
            amount_to_add = self.available_capital * action_amount
            
            # Check constraints
            if amount_to_add < self.min_position_size:
                return False
            
            if amount_to_add > self.available_capital:
                amount_to_add = self.available_capital
            
            # Deduct transaction cost
            amount_to_add -= self.transaction_cost
            
            if amount_to_add <= 0:
                return False
            
            # Update position
            if self.positions[pool_idx]['liquidity'] == 0:
                # New position
                self.positions[pool_idx]['entry_price'] = current_price
                self.positions[pool_idx]['entry_reserve0'] = self.data.iloc[current_data_idx]['reserve0']
                self.positions[pool_idx]['entry_reserve1'] = self.data.iloc[current_data_idx]['reserve1']
                self.positions[pool_idx]['entry_timestep'] = self.current_step
            else:
                # Adding to existing position - weighted average entry price
                current_liquidity = self.positions[pool_idx]['liquidity']
                old_entry = self.positions[pool_idx]['entry_price']
                new_entry = (old_entry * current_liquidity + current_price * amount_to_add) / (current_liquidity + amount_to_add)
                self.positions[pool_idx]['entry_price'] = new_entry
            
            self.positions[pool_idx]['liquidity'] += amount_to_add
            self.available_capital -= (amount_to_add + self.transaction_cost)
            
            return True
        
        elif action_type == 'remove':
            # Calculate amount to remove
            current_liquidity = self.positions[pool_idx]['liquidity']
            amount_to_remove = current_liquidity * action_amount
            
            # Check constraints
            if amount_to_remove < self.min_position_size and amount_to_remove < current_liquidity:
                return False
            
            if amount_to_remove > current_liquidity:
                amount_to_remove = current_liquidity
            
            # Update position
            self.positions[pool_idx]['liquidity'] -= amount_to_remove
            
            # Add liquidity value back to capital (minus IL and plus fees)
            position_value = self._calculate_position_value(pool_idx, current_data_idx)
            value_returned = position_value * (amount_to_remove / (current_liquidity + 1e-8))
            
            self.available_capital += value_returned - self.transaction_cost
            
            # Reset entry if fully closed
            if self.positions[pool_idx]['liquidity'] < 1e-6:
                self.positions[pool_idx]['liquidity'] = 0.0
                self.positions[pool_idx]['entry_price'] = 0.0
                self.positions[pool_idx]['fees_accumulated'] = 0.0
            
            return True
        
        return False
    
    def _calculate_fees(self, data_idx: int) -> float:
        """Calculate fees earned at current timestep."""
        total_fees = 0.0
        
        for pool_idx in range(self.num_pools):
            if self.positions[pool_idx]['liquidity'] > 0:
                # Get pool data
                volume = self.data.iloc[data_idx]['volume']
                total_pool_liquidity = self.data.iloc[data_idx]['reserve0'] + self.data.iloc[data_idx]['reserve1']
                
                # Calculate agent's share of fees
                if total_pool_liquidity > 0:
                    agent_share = self.positions[pool_idx]['liquidity'] / total_pool_liquidity
                    fees = volume * self.fee_tier * agent_share
                    
                    # Accumulate fees
                    self.positions[pool_idx]['fees_accumulated'] += fees
                    total_fees += fees
        
        return total_fees
    
    def _calculate_impermanent_loss(self, data_idx: int) -> float:
        """Calculate impermanent loss for all positions."""
        total_il = 0.0
        
        for pool_idx in range(self.num_pools):
            if self.positions[pool_idx]['liquidity'] > 0:
                entry_price = self.positions[pool_idx]['entry_price']
                current_price = self.data.iloc[data_idx]['price']
                
                if entry_price > 0:
                    # IL formula: 2*sqrt(P_current/P_entry) / (1 + P_current/P_entry) - 1
                    price_ratio = current_price / entry_price
                    il_percentage = 2 * np.sqrt(price_ratio) / (1 + price_ratio) - 1
                    
                    # Apply to position size
                    il_amount = abs(il_percentage) * self.positions[pool_idx]['liquidity']
                    total_il += il_amount
        
        return total_il
    
    def _calculate_volatility_penalty(self, data_idx: int) -> float:
        """Calculate penalty based on volatility exposure."""
        total_penalty = 0.0
        
        for pool_idx in range(self.num_pools):
            if self.positions[pool_idx]['liquidity'] > 0:
                volatility = self.data.iloc[data_idx]['volatility_5']
                position_size = self.positions[pool_idx]['liquidity']
                
                penalty = self.volatility_penalty_coef * volatility * position_size
                total_penalty += penalty
        
        return total_penalty
    
    def _calculate_reward(
        self, 
        fees: float, 
        il: float, 
        volatility_penalty: float,
        action_valid: bool
    ) -> float:
        """Calculate the reward for this timestep."""
        # Base reward from fees and IL
        reward = self.fee_weight * fees - self.il_weight * il - volatility_penalty
        
        # Penalty for invalid actions
        if not action_valid:
            reward -= 1.0
        
        # Normalize reward (optional)
        # reward = reward / self.initial_capital
        
        return reward
    
    def _calculate_position_value(self, pool_idx: int, data_idx: int) -> float:
        """Calculate current value of a position."""
        if self.positions[pool_idx]['liquidity'] == 0:
            return 0.0
        
        # Value = initial liquidity - IL + accumulated fees
        initial_value = self.positions[pool_idx]['liquidity']
        
        # Calculate IL
        entry_price = self.positions[pool_idx]['entry_price']
        current_price = self.data.iloc[data_idx]['price']
        
        if entry_price > 0:
            price_ratio = current_price / entry_price
            il_percentage = 2 * np.sqrt(price_ratio) / (1 + price_ratio) - 1
            il_amount = abs(il_percentage) * initial_value
        else:
            il_amount = 0.0
        
        # Add fees
        fees = self.positions[pool_idx]['fees_accumulated']
        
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
            if self.positions[pool_idx]['liquidity'] > 0:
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
            reserve0 = row['reserve0']
            reserve1 = row['reserve1']
            reserve_ratio = row['reserve_ratio']
            price = row['price']
            price_change_1 = row['price_change_1']
            price_change_5 = row['price_change_5']
            price_change_20 = row['price_change_20']
            volume = row['volume']
            volume_ma_5 = row['volume_ma_5']
            volume_ma_20 = row['volume_ma_20']
            volatility_5 = row['volatility_5']
            volatility_20 = row['volatility_20']
            
            # Normalize if needed
            if self.normalize_state:
                reserve0 = (reserve0 - self.norm_mean.get('reserve0', 0)) / self.norm_std.get('reserve0', 1)
                reserve1 = (reserve1 - self.norm_mean.get('reserve1', 0)) / self.norm_std.get('reserve1', 1)
                reserve_ratio = (reserve_ratio - self.norm_mean.get('reserve_ratio', 0)) / self.norm_std.get('reserve_ratio', 1)
                price = (price - self.norm_mean.get('price', 0)) / self.norm_std.get('price', 1)
                volume = (volume - self.norm_mean.get('volume', 0)) / self.norm_std.get('volume', 1)
            
            # Agent position features
            liquidity = self.positions[pool_idx]['liquidity']
            total_capital = self.initial_capital
            position_percentage = liquidity / total_capital if total_capital > 0 else 0
            duration = self.current_step - self.positions[pool_idx]['entry_timestep']
            unrealized_pnl = self._calculate_position_value(pool_idx, current_data_idx) - liquidity
            
            pool_features = [
                reserve0, reserve1, reserve_ratio,
                price, price_change_1, price_change_5, price_change_20,
                volume, volume_ma_5, volume_ma_20,
                volatility_5, volatility_20,
                liquidity, position_percentage, duration, unrealized_pnl,
                self.fee_tier
            ]
            
            state_components.extend(pool_features)
        
        # Global features
        total_value = self._calculate_total_value()
        capital_utilization = 1.0 - (self.available_capital / total_value) if total_value > 0 else 0
        
        global_features = [
            self.available_capital / self.initial_capital,  # Normalized
            total_value / self.initial_capital,  # Normalized
            self.current_step / self.max_episode_steps,  # Normalized
            capital_utilization
        ]
        
        state_components.extend(global_features)
        
        return np.array(state_components, dtype=np.float32)
    
    def render(self, mode: str = 'human') -> None:
        """Render the environment state."""
        if mode == 'human':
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
                liquidity = self.positions[pool_idx]['liquidity']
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
            'total_return_pct': total_return,
            'final_value': total_value,
            'total_fees_earned': self.total_fees_earned,
            'total_il_incurred': self.total_il_incurred,
            'total_volatility_penalty': self.total_volatility_penalty,
            'cumulative_reward': sum(self.episode_rewards),
            'num_steps': self.current_step,
            'avg_reward_per_step': np.mean(self.episode_rewards) if self.episode_rewards else 0,
            'sharpe_ratio': self._calculate_sharpe_ratio(),
            'max_drawdown': self._calculate_max_drawdown()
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