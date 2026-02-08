import numpy as np
from dqn_environment.baseline_strategy import BaselineStrategy
from dqn_environment.environment import AMMEnvironment

class EqualWeightStrategy(BaselineStrategy):
    """Equal weight allocation across pools."""
    
    def __init__(self, env: AMMEnvironment, rebalance_freq: int = 50):
        super().__init__(env)
        self.name = "Equal Weight"
        self.rebalance_freq = rebalance_freq
        self.step_count = 0
        self.has_initial_allocation = False
    
    def get_action(self, state: np.ndarray) -> np.ndarray:
        """Allocate equally, rebalance periodically."""
        if not self.has_initial_allocation:
            self.has_initial_allocation = True
            return 3  # Add 100%
        
        self.step_count += 1
        
        # Rebalance every N steps
        if self.step_count % self.rebalance_freq == 0:
            # For simplicity, just hold in single pool case
            return 0
        
        return 0  # Hold
    
    def reset(self) -> None:
        self.step_count = 0
        self.has_initial_allocation = False