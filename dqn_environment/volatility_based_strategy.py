import numpy as np
from dqn_environment.baseline_strategy import BaselineStrategy
from dqn_environment.environment import AMMEnvironment

class VolatilityBasedStrategy(BaselineStrategy):
    """Avoid high volatility periods."""
    
    def __init__(self, env: AMMEnvironment, volatility_threshold: float = 0.5):
        super().__init__(env)
        self.name = "Volatility-Based"
        self.volatility_threshold = volatility_threshold
    
    def get_action(self, state: np.ndarray) -> np.ndarray:
        """Remove liquidity during high volatility, add during low volatility."""
        # Extract volatility from state (simplified)
        current_volatility = state[10] if len(state) > 10 else 0
        
        if current_volatility > self.volatility_threshold:
            return 6  # Remove 100%
        elif current_volatility < self.volatility_threshold / 2:
            return 3  # Add 100%
        else:
            return 0  # Hold
    
    def reset(self) -> None:
        pass