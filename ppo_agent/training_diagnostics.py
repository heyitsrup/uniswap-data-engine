from gym_environment import ENV_CONFIG
import numpy as np
import matplotlib.pyplot as plt
plt.style.use('seaborn-v0_8-darkgrid')

def smooth(x, w=10):
    """Simple moving average for readability."""    
    if len(x) < w:
        return np.array(x)
    return np.convolve(x, np.ones(w) / w, mode='valid')

def plot_training_diagnostics(reward_logger):
    ts  = reward_logger.episode_timesteps
    rwd = reward_logger.episode_rewards
    fees = reward_logger.episode_fees
    il   = reward_logger.episode_il
    vals = reward_logger.episode_values

    n_episodes = len(rwd)
    
    if n_episodes > 0:
        fig, axes = plt.subplots(2, 2, figsize=(14, 9))
        fig.suptitle('PPO Training Diagnostics', fontsize=14, fontweight='bold')

        # 1. Episode reward
        ax = axes[0, 0]
        ax.plot(ts, rwd, alpha=0.3, color='steelblue', linewidth=0.8, label='Raw')
        if len(rwd) >= 10:
            ax.plot(ts[9:], smooth(rwd), color='steelblue', linewidth=2, label='MA-10')
        ax.axhline(0, color='black', linewidth=0.7, linestyle='--', alpha=0.5)
        ax.set_title('Episode Reward')
        ax.set_xlabel('Timestep')
        ax.set_ylabel('Cumulative Reward')
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3)

        # 2. Fees vs IL per episode
        ax = axes[0, 1]
        ax.plot(ts, fees, alpha=0.4, color='green',  linewidth=0.8, label='Fees (raw)')
        ax.plot(ts, il,   alpha=0.4, color='orange', linewidth=0.8, label='IL (raw)')
        if len(fees) >= 10:
            ax.plot(ts[9:], smooth(fees), color='green',  linewidth=2, label='Fees MA-10')
            ax.plot(ts[9:], smooth(il),   color='orange', linewidth=2, label='IL MA-10')
        ax.set_title('Fees Earned vs Impermanent Loss per Episode')
        ax.set_xlabel('Timestep')
        ax.set_ylabel('USD')
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3)

        # 3. Portfolio value
        ax = axes[1, 0]
        ax.plot(ts, vals, alpha=0.3, color='purple', linewidth=0.8, label='Raw')
        if len(vals) >= 10:
            ax.plot(ts[9:], smooth(vals), color='purple', linewidth=2, label='MA-10')
        ax.axhline(ENV_CONFIG['initial_capital'], color='black', linewidth=0.8,
                linestyle='--', alpha=0.6, label='Initial Capital')
        ax.set_title('Final Portfolio Value per Episode')
        ax.set_xlabel('Timestep')
        ax.set_ylabel('Value ($)')
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3)

        # 4. Fee / IL ratio
        ax = axes[1, 1]
        ratio = [f / (i + 1e-8) for f, i in zip(fees, il)]
        ax.plot(ts, ratio, alpha=0.3, color='teal', linewidth=0.8, label='Raw')
        if len(ratio) >= 10:
            ax.plot(ts[9:], smooth(ratio), color='teal', linewidth=2, label='MA-10')
        ax.axhline(1.0, color='red', linewidth=0.8, linestyle='--', alpha=0.6,
                label='Fee = IL (break-even)')
        ax.set_title('Fee / IL Ratio  (>1 = fees exceed losses)')
        ax.set_xlabel('Timestep')
        ax.set_ylabel('Ratio')
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3)

        plt.tight_layout()
        plt.show()
