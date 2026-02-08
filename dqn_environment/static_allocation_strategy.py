import numpy as np
from dqn_environment.baseline_strategy import BaselineStrategy
from dqn_environment.environment import AMMEnvironment

class StaticAllocationStrategy(BaselineStrategy):
    """Static allocation strategy - allocate once and hold."""
    
    def __init__(self, env: AMMEnvironment, allocation_pct: float = 1.0):
        super().__init__(env)
        self.name = "Static Allocation"
        self.allocation_pct = allocation_pct
        self.has_allocated = False
    
    def get_action(self, state: np.ndarray) -> np.ndarray:
        """Allocate once at the start, then hold."""
        if not self.has_allocated:
            self.has_allocated = True
            # Action 3 = add 100% (or scaled by allocation_pct)
            if self.allocation_pct >= 1.0:
                return 3
            elif self.allocation_pct >= 0.5:
                return 2
            else:
                return 1
        else:
            # Action 0 = hold
            return 0
    
    def reset(self) -> None:
        self.has_allocated = False