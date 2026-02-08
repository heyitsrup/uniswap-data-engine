import numpy as np
from dqn_environment.environment import AMMEnvironment

class BaselineStrategy:
    """Base class for baseline strategies."""
    
    def __init__(self, env: AMMEnvironment):
        self.env = env
        self.name = "Base Strategy"
    
    def get_action(self, state: np.ndarray) -> np.ndarray:
        """Get action based on strategy."""
        raise NotImplementedError
    
    def reset(self) -> None:
        """Reset strategy state."""
        pass