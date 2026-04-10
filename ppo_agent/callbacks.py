from stable_baselines3.common.callbacks import BaseCallback
from gym_environment import ENV_CONFIG

class ExplainedVarianceCallback(BaseCallback):
    """Records explained variance from SB3's internal logger after each update."""

    def __init__(self):
        super().__init__(verbose=0)
        self.ev_timesteps: list[int]   = []
        self.ev_values:    list[float] = []

    def _on_step(self) -> bool:
        return True

    def _on_rollout_end(self) -> None:
        ev = self.logger.name_to_value.get('train/explained_variance')
        if ev is not None:
            self.ev_timesteps.append(self.num_timesteps)
            self.ev_values.append(float(ev))

class RewardLoggerCallback(BaseCallback):
    def __init__(self, verbose: int = 0):
        super().__init__(verbose)
        self.episode_timesteps: list = []
        self.episode_rewards:   list = []
        self.episode_fees:      list = []
        self.episode_il:        list = []
        self.episode_values:    list = []
        self.episode_actions:   list = []   # ← add this
        self._step_actions:     list = []   # ← and this (episode buffer)

    def _on_step(self) -> bool:
        # Accumulate actions each step
        actions = self.locals.get('actions', [])
        if len(actions):
            self._step_actions.append(int(actions[0]))   # ← add this block

        for info in self.locals.get('infos', []):
            ep = info.get('episode')
            if ep is None:
                continue
            self.episode_timesteps.append(self.num_timesteps)
            self.episode_rewards.append(float(ep['r']))
            self.episode_fees.append(float(info.get('fees_earned',   0.0)))
            self.episode_il.append(  float(info.get('impermanent_loss',     0.0)))
            self.episode_values.append(float(info.get('total_value', 0.0)))
            self.episode_actions.append(list(self._step_actions))  # ← add this
            self._step_actions = []                                 # ← and this
        return True

class TrainingProgressCallback(BaseCallback):
    """Prints a clean summary line every N episodes — no SB3 table spam."""

    def __init__(self, total_timesteps: int, print_freq: int = 10):
        super().__init__(verbose=0)
        self.total_timesteps = total_timesteps
        self.print_freq      = print_freq
        self._ep_count       = 0
        self._ep_reward      = 0.0

    def _on_step(self) -> bool:
        self._ep_reward += float(self.locals.get('rewards', [0])[0])
        if self.locals.get('dones', [False])[0]:
            self._ep_count += 1
            if self._ep_count % self.print_freq == 0:
                pct = 100 * self.num_timesteps / self.total_timesteps
                print(
                    f'  Episode {self._ep_count:>5d} | '
                    f'Steps {self.num_timesteps:>7,}/{self.total_timesteps:,} ({pct:4.1f}%) | '
                    f'Reward {self._ep_reward:+.5f}'
                )
            self._ep_reward = 0.0
        return True