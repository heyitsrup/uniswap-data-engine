from stable_baselines3.common.callbacks import BaseCallback
from gym_environment import ENV_CONFIG

class RewardLoggerCallback(BaseCallback):
    """
    Logs episode-level metrics during training.
    Stores: timestep, mean_reward, fees, IL, portfolio value.
    """

    def __init__(self, verbose: int = 0):
        super().__init__(verbose)
        self.episode_rewards:  list = []
        self.episode_fees:     list = []
        self.episode_il:       list = []
        self.episode_values:   list = []
        self.episode_timesteps: list = []
        self._ep_reward = 0.0

    def _on_step(self) -> bool:
        # infos is a list (one per env); index 0 for DummyVecEnv
        info = self.locals.get('infos', [{}])[0]
        reward = self.locals.get('rewards', [0])[0]
        self._ep_reward += float(reward)

        done = self.locals.get('dones', [False])[0]
        if done:
            self.episode_rewards.append(self._ep_reward)
            self.episode_fees.append(info.get('cumulative_fees', 0))
            self.episode_il.append(info.get('cumulative_il', 0))
            self.episode_values.append(info.get('total_value', ENV_CONFIG['initial_capital']))
            self.episode_timesteps.append(self.num_timesteps)
            self._ep_reward = 0.0

        return True   # returning False stops training