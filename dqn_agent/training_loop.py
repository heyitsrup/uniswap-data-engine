import os
import numpy as np
from typing import Dict
from dqn_agent import DQNAgent
from dqn_environment import AMMEnvironment
from config import RANDOM_SEED

def run_training(env: AMMEnvironment, agent: DQNAgent, config: Dict) -> Dict:
    """Full training loop. Returns per-episode metric dictionary."""

    metrics = {
        'episode_rewards' : [],
        'episode_fees'    : [],
        'episode_il'      : [],
        'episode_returns' : [],
        'epsilon_history' : [],
        'loss_per_episode': [],
    }

    WINDOW             = 50
    best_mean_reward   = -np.inf
    episodes_no_improve = 0

    for episode in range(1, config['num_episodes'] + 1):
        state, _ = env.reset(seed=RANDOM_SEED + episode)
        done      = False
        ep_losses = []

        while not done:
            valid_actions = env.get_valid_actions()
            action = agent.select_action_masked(state, valid_actions, training=True)
            next_state, reward, terminated, truncated, info = env.step(action)
            done = terminated or truncated

            agent.store_transition(state, action, reward, next_state, done)
            loss = agent.train_step()
            if loss is not None:
                ep_losses.append(loss)

            state = next_state

        agent.decay_epsilon(episode)

        stats = env.get_episode_statistics()
        metrics['episode_rewards'].append(stats['cumulative_reward'])
        metrics['episode_fees'].append(stats['total_fees_earned'])
        metrics['episode_il'].append(stats['total_il_incurred'])
        metrics['episode_returns'].append(stats['total_return_pct'])
        metrics['epsilon_history'].append(agent.epsilon)
        metrics['loss_per_episode'].append(
            float(np.mean(ep_losses)) if ep_losses else 0.0
        )

        # FIXED — don't start the patience clock until epsilon is below 0.3
        EXPLOITATION_THRESHOLD = 0.3

        if episode >= WINDOW:
            recent_mean = np.mean(metrics['episode_rewards'][-WINDOW:])
            if recent_mean > best_mean_reward:
                best_mean_reward    = recent_mean
                episodes_no_improve = 0
                agent.save(os.path.join(config['checkpoint_dir'], 'best.pt'))
            elif agent.epsilon < EXPLOITATION_THRESHOLD:  # ← only count when exploiting
                episodes_no_improve += 1

            if episodes_no_improve >= config['early_stop_patience']:
                print(f"\nEarly stop at episode {episode} "
                    f"(no improvement for {config['early_stop_patience']} episodes)")
                break

        # Periodic checkpoint
        if episode % config['save_every'] == 0:
            agent.save(os.path.join(config['checkpoint_dir'], f'ep_{episode}.pt'))

        # Progress log
        if episode % 100 == 0:
            recent = np.mean(metrics['episode_rewards'][-WINDOW:])
            print(
                f"Ep {episode:4d}/{config['num_episodes']}  "
                f"ε={agent.epsilon:.3f}  "
                f"reward(mean{WINDOW})={recent:+.4f}  "
                f"loss={metrics['loss_per_episode'][-1]:.5f}  "
                f"best={best_mean_reward:+.4f}"
            )

    return metrics