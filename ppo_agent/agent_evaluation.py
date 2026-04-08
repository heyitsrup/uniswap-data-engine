from config import MODEL_DIR
from stable_baselines3 import PPO
from gym_environment import AMMEnvironment
from config import ENV_CONFIG, ACTION_LABELS
import matplotlib.pyplot as plt
plt.style.use('seaborn-v0_8-darkgrid')
import numpy as np

def load_best_model(model, vec_env):
    # Load best checkpoint saved by EvalCallback
    best_model_path = str(MODEL_DIR / 'best' / 'best_model')
    try:
        best_model = PPO.load(best_model_path, env=vec_env)
        print(f'Loaded best model from: {best_model_path}')
    except Exception:
        print('Best checkpoint not found — using final model for evaluation.')
        best_model = model
    
    return best_model

def run_ppo_episode(ppo_model, env: AMMEnvironment, seed: int = 0, deterministic: bool = True):
    """
    Run one complete episode with the given PPO model.
    Returns per-step metrics as a dict of lists.
    """
    obs, _ = env.reset(seed=seed)
    done = False
    records = dict(
        rewards=[], fees=[], il=[], values=[],
        actions=[], capital=[], positions=[],
    )

    while not done:
        action, _state = ppo_model.predict(obs, deterministic=deterministic)
        obs, reward, terminated, truncated, info = env.step(int(action))
        done = terminated or truncated

        records['rewards'].append(reward)
        records['fees'].append(info['fees_earned'])
        records['il'].append(info['impermanent_loss'])
        records['values'].append(info['total_value'])
        records['actions'].append(int(action))
        records['capital'].append(info['available_capital'])
        records['positions'].append(info['positions'].get(0, 0.0))

    records['stats'] = env.get_episode_statistics()
    return records

def plot_episode_metrics(ppo_result):
    fig, axes = plt.subplots(2, 3, figsize=(16, 9))
    fig.suptitle('PPO Agent — Evaluation Episode', fontsize=14, fontweight='bold')

    steps = range(len(ppo_result['rewards']))

    # 1. Cumulative reward
    ax = axes[0, 0]
    ax.plot(np.cumsum(ppo_result['rewards']), color='steelblue', linewidth=1.8)
    ax.axhline(0, color='black', linewidth=0.7, linestyle='--', alpha=0.5)
    ax.set_title('Cumulative Reward')
    ax.set_xlabel('Step')
    ax.set_ylabel('Reward')
    ax.grid(True, alpha=0.3)

    # 2. Portfolio value
    ax = axes[0, 1]
    ax.plot(ppo_result['values'], color='purple', linewidth=1.8)
    ax.axhline(ENV_CONFIG['initial_capital'], color='black', linewidth=0.8,
            linestyle='--', alpha=0.5, label='Initial Capital')
    ax.set_title('Portfolio Value')
    ax.set_xlabel('Step')
    ax.set_ylabel('Value ($)')
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)

    # 3. Fees vs IL (per step)
    ax = axes[0, 2]
    ax.plot(ppo_result['fees'], color='green',  linewidth=1.4, label='Fees')
    ax.plot(ppo_result['il'],   color='orange', linewidth=1.4, label='IL')
    ax.set_title('Fee Income vs IL per Step')
    ax.set_xlabel('Step')
    ax.set_ylabel('USD')
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)

    # 4. Capital vs Position size
    ax = axes[1, 0]
    ax.stackplot(
        steps,
        ppo_result['capital'],
        ppo_result['positions'],
        labels=['Available Capital', 'Deployed (Pool 0)'],
        colors=['#5B9BD5', '#ED7D31'],
        alpha=0.8,
    )
    ax.set_title('Capital Allocation Over Time')
    ax.set_xlabel('Step')
    ax.set_ylabel('USD')
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)

    # 5. Action histogram
    ax = axes[1, 1]
    action_counts = np.bincount(ppo_result['actions'], minlength=7)
    colors_bar = ['#4472C4', '#70AD47', '#70AD47', '#70AD47',
                '#FF0000', '#FF0000', '#FF0000']
    bars = ax.bar(
        [ACTION_LABELS[i] for i in range(7)],
        action_counts,
        color=colors_bar,
        alpha=0.85,
        edgecolor='white',
    )
    for bar, count in zip(bars, action_counts):
        if count > 0:
            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.3,
                    str(count), ha='center', va='bottom', fontsize=8)
    ax.set_title('Action Distribution')
    ax.set_xlabel('Action')
    ax.set_ylabel('Count')
    ax.set_xticklabels([ACTION_LABELS[i] for i in range(7)], rotation=30, ha='right', fontsize=8)
    ax.grid(True, alpha=0.3, axis='y')

    # 6. Action timeline
    ax = axes[1, 2]
    cmap = plt.colormaps['tab10']
    for step, action in enumerate(ppo_result['actions']):
        ax.axvline(step, color=cmap(action / 7), linewidth=1.0, alpha=0.7)
    from matplotlib.patches import Patch
    legend_elements = [Patch(facecolor=cmap(i/7), label=ACTION_LABELS[i]) for i in range(7)]
    ax.legend(handles=legend_elements, fontsize=6, loc='upper right', ncol=2)
    ax.set_title('Action Timeline')
    ax.set_xlabel('Step')
    ax.set_yticks([])
    ax.grid(True, alpha=0.2, axis='x')

    plt.tight_layout()
    plt.show()