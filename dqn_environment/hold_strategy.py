import numpy as np
from dqn_environment.baseline_strategy import BaselineStrategy
from dqn_environment.environment import AMMEnvironment

class HoldStrategy(BaselineStrategy):
    """Do nothing - hold cash."""
    
    def __init__(self, env: AMMEnvironment):
        super().__init__(env)
        self.name = "Hold (No Action)"
    
    def get_action(self, state: np.ndarray) -> np.ndarray:
        """Always hold."""
        return 0