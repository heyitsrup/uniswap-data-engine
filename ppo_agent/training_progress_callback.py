from stable_baselines3.common.callbacks import BaseCallback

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