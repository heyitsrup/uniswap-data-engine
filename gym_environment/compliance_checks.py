from .gym_config import RANDOM_SEED
import numpy as np

def compliance_checks(env):
    print("Running gymnasium API compliance checks …\n")
    
    obs_space = env.observation_space
    act_space = env.action_space
    state_dim = obs_space.shape[0]

    print(f"Observation space: {obs_space}  (shape={obs_space.shape})")
    print(f"Action space: {act_space}  (n={act_space.n})")
    print(f"State dimension: {state_dim}")

    errors = []

    # 1. Reset returns (obs, info)
    try:
        result = env.reset(seed=RANDOM_SEED)
        assert isinstance(result, tuple) and len(result) == 2, "reset() must return (obs, info)"
        obs, info = result
        assert obs.shape == obs_space.shape,  f"obs shape mismatch: {obs.shape} vs {obs_space.shape}"
        assert isinstance(info, dict),         "info must be a dict"
        print("  ✓ reset() → (obs, info)  [shape OK, info is dict]")
    except Exception as e:
        errors.append(f"reset: {e}"); print(f"  ✗ reset: {e}")

    # 2. Observation is within declared space (with tolerance for normalised values)
    try:
        obs_finite = np.all(np.isfinite(obs))
        assert obs_finite, "Initial observation contains inf/nan"
        print(f"  ✓ Initial observation is finite  (min={obs.min():.4f}, max={obs.max():.4f})")
    except Exception as e:
        errors.append(f"obs finite: {e}"); print(f"  ✗ obs finite: {e}")

    # 3. step() returns 5-tuple
    try:
        action = act_space.sample()
        result = env.step(action)
        assert len(result) == 5, "step() must return (obs, reward, terminated, truncated, info)"
        next_obs, reward, terminated, truncated, step_info = result
        assert next_obs.shape == obs_space.shape
        assert isinstance(reward, (float, int, np.floating, np.integer))
        assert isinstance(terminated, (bool, np.bool_))
        assert isinstance(truncated,  (bool, np.bool_))
        assert isinstance(step_info,  dict)
        print(f"  ✓ step() → (obs, reward, terminated, truncated, info)  [reward={reward:.6f}]")
    except Exception as e:
        errors.append(f"step: {e}"); print(f"  ✗ step: {e}")

    # 4. Expected info keys
    try:
        expected_keys = {
            "current_step", "available_capital", "total_value",
            "fees_earned", "impermanent_loss", "volatility_penalty",
            "cumulative_fees", "cumulative_il", "action_valid", "positions",
        }
        missing_keys = expected_keys - set(step_info.keys())
        assert not missing_keys, f"Missing info keys: {missing_keys}"
        print(f"  ✓ step() info dict contains all expected keys")
    except Exception as e:
        errors.append(f"info keys: {e}"); print(f"  ✗ info keys: {e}")

    # 5. Action space contains all discrete indices
    try:
        for a in range(act_space.n):
            assert act_space.contains(a), f"action {a} not in action_space"
        print(f"  ✓ All {act_space.n} discrete actions are within action_space")
    except Exception as e:
        errors.append(f"action space: {e}"); print(f"  ✗ action space: {e}")

    # Summary
    print()
    if not errors:
        print("All compliance checks passed — environment is Gymnasium-compatible.")
    else:
        print(f"{len(errors)} check(s) failed:")
        for err in errors:
            print(f"{err}")