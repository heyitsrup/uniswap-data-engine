# ========================
# EXTRACTION
# ========================

import os
import sys
import time
from dotenv import load_dotenv

from extract_data import (
    CodexClient,
    DEXDataFetcher,
    BulkExtractor,
    POOL_TO_EXTRACT,
    validate_pool_config
)

load_dotenv()

def fetch_api_key():
    api_key = os.getenv("CODEX_API_KEY")
    if not api_key:
        print("Missing CODEX_API_KEY")
        print("\nGet API key from: https://dashboard.codex.io/dashboard/api-keys")
        print("Then: update or create .env with CODEX_API_KEY={your-api-key-here}")
        sys.exit(1)
    return api_key

def extract_single_pool(client, start_timestamp, end_timestamp):
    if not validate_pool_config(POOL_TO_EXTRACT):
        print("Invalid pool configuration")
        sys.exit(1)
    
    print(f"\Starting extraction for {POOL_TO_EXTRACT.pool_name}")

    fetcher = DEXDataFetcher(
        api_client=client,
        pool_config=POOL_TO_EXTRACT
    )

    extractor = BulkExtractor(
        fetcher=fetcher,
        rate_limit_delay=0  # disable internal delay
    )

    swaps_file = f"raw_data/{POOL_TO_EXTRACT.pool_name}_swaps.csv"
    extractor.extract_swaps(
        output_file=swaps_file,
        start_timestamp=start_timestamp,
        end_timestamp=end_timestamp
    )
    print(f"Extracted swaps for pool: {POOL_TO_EXTRACT.pool_name}")

    liquidity_file = f"raw_data/{POOL_TO_EXTRACT.pool_name}_liquidity.csv"
    extractor.extract_liquidity_events(
        output_file=liquidity_file,
        start_timestamp=start_timestamp,
        end_timestamp=end_timestamp
    )
    print(f"Extracted liquidity events for pool: {POOL_TO_EXTRACT.pool_name}")

    print(f"Extraction complete for {POOL_TO_EXTRACT.pool_name}")

def run_extraction():
    print("=" * 60)
    print("STEP 1: Extracting data")
    print("=" * 60)

    api_key = fetch_api_key()
    client = CodexClient(api_key=api_key)

    start_timestamp = 1772323200    # 01-03-2026
    end_timestamp = 1774911600      # 31-03-2026

    extract_single_pool(client, start_timestamp, end_timestamp)


# ========================
# COMPILATION
# ========================

import subprocess
from pathlib import Path

RAW_DATA_DIR = Path("raw_data")
OUTPUT_DIR = Path("processed_data")
CPP_DIR = Path("data_engine")
CPP_BINARY = CPP_DIR / "data_engine"

WINDOW_SIZE = 900

def compile_cpp():
    print("\nChecking C++ data engine...")

    if not CPP_BINARY.exists():
        print("Binary not found. Compiling...")

        source_files = [
            CPP_DIR / "preprocess_data.cpp",
            CPP_DIR / "ingestion/data_loader.cpp",
            CPP_DIR / "engine/metrics_calculator.cpp",
            CPP_DIR / "engine/feature_engineer.cpp",
            CPP_DIR / "engine/pool_state.cpp",
            CPP_DIR / "aggregator/time_windowing.cpp",
            CPP_DIR / "aggregator/dataset_writer.cpp",
        ]

        try:
            subprocess.run(
                [
                    "g++",
                    "-std=c++17",
                    "-g",
                    "-O0",
                    "-Wall",
                    "-Wextra",
                    "-o",
                    str(CPP_BINARY),
                    *[str(f) for f in source_files]
                ],
                check=True,
                stderr=subprocess.PIPE,
                text=True
            )
            print("Compilation successful")

        except subprocess.CalledProcessError as e:
            print("Compilation failed")
            print(e.stderr)
            sys.exit(1)
    else:
        print("Data engine binary exists")


# ========================
# PREPROCESSING
# ========================

def process_pool():
    swaps_file = RAW_DATA_DIR / f"{POOL_TO_EXTRACT.pool_name}_swaps.csv"
    liquidity_file = RAW_DATA_DIR / f"{POOL_TO_EXTRACT.pool_name}_liquidity.csv"
    output_file = OUTPUT_DIR / f"{POOL_TO_EXTRACT.pool_name}_aggregated.csv"

    if not swaps_file.exists():
        return f"Missing swaps file: {swaps_file}"
    
    if not liquidity_file.exists():
        return f"Missing liquidity file: {liquidity_file}"

    swaps_lines = sum(1 for _ in open(swaps_file))
    liquidity_lines = sum(1 for _ in open(liquidity_file))

    if swaps_lines <= 1 and liquidity_lines <= 1:
        return "Both files empty, skipping"

    try:
        subprocess.run(
            [
                str(CPP_BINARY),
                str(swaps_file),
                str(liquidity_file),
                str(output_file),
                str(WINDOW_SIZE)
            ],
            check=True
        )

        if output_file.exists():
            output_lines = sum(1 for _ in open(output_file))
            return f"Success: {output_lines} rows"
        else:
            return "Output not created"

    except subprocess.CalledProcessError:
        return "Processing failed"


def run_preprocessing():
    print("\n" + "=" * 60)
    print("STEP 2: Compiling data engine")
    print("=" * 60)

    compile_cpp()

    print("\n" + "=" * 60)
    print("STEP 3: Running data engine")
    print("=" * 60)

    OUTPUT_DIR.mkdir(exist_ok=True)

    if not RAW_DATA_DIR.exists():
        print(f"Missing directory: {RAW_DATA_DIR}")
        sys.exit(1)

    process_pool()

    print("\n" + "=" * 60)

# ========================
# ENVIRONMENT 
# ========================

from gym_environment import (
    AMMEnvironment,
    compliance_checks,
    ENV_CONFIG
)

from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import DummyVecEnv

def check_data(data_path):
    if not data_path.exists():
        print(f"ERROR: Data file not found at {data_path}")
    
    print(f"Data file found: {data_path}")

def init_env(data_path):
    print(f"\nInitializing environment with data from: {data_path}")
    try:
        env = AMMEnvironment(data_path=data_path, **ENV_CONFIG)
        print('Environment created successfully!\n')
    except Exception as e:
        print(f'Environment creation failed: {e}')
        raise
    return env

def run_environment():
    print("\n" + "=" * 60)
    print("STEP 4: Check data path")
    print("=" * 60)

    data_path = OUTPUT_DIR / f"{POOL_TO_EXTRACT.pool_name}_aggregated.csv"
    check_data(data_path)

    print("\n" + "=" * 60)
    print("STEP 5: Initialize environment")
    print("=" * 60)

    base_env = init_env(data_path)

    eval_env = init_env(data_path)

    print("\n" + "=" * 60)
    print("STEP 6: Run compliance checks")
    print("=" * 60) 

    print("\nBase environment checks:")
    compliance_checks(base_env)

    print("\nEvaluation environment checks:")
    compliance_checks(eval_env)

    return base_env, eval_env

# ========================
# PPO AGENT
# ========================

from ppo_agent import (
    RewardLoggerCallback,
    TrainingProgressCallback,
    ExplainedVarianceCallback,
    plot_training_diagnostics,
    PPO_CONFIG,
    LOG_DIR,
    MODEL_DIR,
    TOTAL_TIMESTEPS
)
from stable_baselines3.common.callbacks import EvalCallback, CallbackList
from stable_baselines3 import PPO

SAVE_DIR = Path("eval_results")

def init_ppo_agent(base_env, eval_env):
    monitor_env = Monitor(base_env, filename=str(LOG_DIR / 'train'))
    vec_env = DummyVecEnv([lambda: monitor_env])

    reward_logger = RewardLoggerCallback(verbose=0)

    eval_callback = EvalCallback(
        eval_env,
        best_model_save_path = str(MODEL_DIR / 'best'),
        log_path             = str(LOG_DIR / 'eval'),
        eval_freq            = 2_000,
        n_eval_episodes      = 3,
        deterministic        = True,
        render               = False,
        verbose              = 1,
    )

    policy_kwargs = dict(net_arch=[dict(pi=[128, 128], vf=[128, 128])])

    model = PPO(
        policy        = 'MlpPolicy',
        env           = vec_env,
        policy_kwargs = policy_kwargs,
        **PPO_CONFIG,
    )

    print('PPO model created.')
    print(f'  Policy network : {policy_kwargs["net_arch"]}')
    total_params = sum(p.numel() for p in model.policy.parameters())
    print(f'  Total params   : {total_params:,}')

    return model, reward_logger, eval_callback, vec_env

def train_model(model, reward_logger, eval_callback, eval_env, explained_variance_callback):
    model.verbose = 0

    progress_cb = TrainingProgressCallback(TOTAL_TIMESTEPS, print_freq=10)
    callbacks   = CallbackList([reward_logger, eval_callback, progress_cb, explained_variance_callback])

    print(f'Training PPO for {TOTAL_TIMESTEPS:,} timesteps ...')
    print(f'  State dim  : {eval_env.observation_space.shape[0]}')
    print(f'  Action dim : {eval_env.action_space.n}')
    print(f'  Episode len: {ENV_CONFIG["max_episode_steps"]} steps')
    print()

    t0 = time.time()
    model.learn(total_timesteps=TOTAL_TIMESTEPS, callback=callbacks, progress_bar=False)
    elapsed = time.time() - t0

    print(f'\nTraining complete -- {TOTAL_TIMESTEPS:,} steps in {elapsed:.1f}s '
        f'({TOTAL_TIMESTEPS / elapsed:,.0f} steps/sec)')

def run_ppo_agent(base_env, eval_env):
    print("\n" + "=" * 60)
    print("STEP 7: Initialize PPO agent")
    print("=" * 60)

    model, reward_logger, eval_callback, vec_env = init_ppo_agent(base_env, eval_env)

    explained_variance_callback = ExplainedVarianceCallback()

    print("\n" + "=" * 60)
    print("STEP 8: Train PPO agent")
    print("=" * 60)

    train_model(model, reward_logger, eval_callback, eval_env, explained_variance_callback)

    model.save(str(MODEL_DIR / 'ppo_amm_final'))
    print(f'Model saved -> {MODEL_DIR / "ppo_amm_final"}')

    print("\n" + "=" * 60)
    print("Step 9: Training diagnostics")
    print("=" * 60)

    training_path = None
    if SAVE_DIR:
        training_path = str(SAVE_DIR / "training_diagnostics.png")
    
    plot_training_diagnostics(reward_logger=reward_logger, explained_variance_callback=explained_variance_callback, save_path=training_path)

    return model, vec_env, eval_env

# ========================
# EVALUTION
# ========================
import numpy as np
from ppo_agent import (
    load_best_model,
    run_ppo_episode,
    plot_episode_metrics,
    inspect_policy,
    plot_policy_inspection,
    plot_feature_action_correlation,
    run_comprehensive_evaluation,
    plot_comparison_results
)

def run_evaluation(model, vec_env, eval_env):
    print("\n" + "=" * 60)
    print("STEP 9: Load best model and run evaluation episode")
    print("=" * 60)

    best_model = load_best_model(model=model, vec_env=vec_env)
    results = run_comprehensive_evaluation(
        ppo_model=best_model,
        env=eval_env,
        n_episodes=30,
        deterministic=True,
    )

    comparison_path = None
    if SAVE_DIR:
        comparison_path = str(SAVE_DIR / "strategy_comparison.png")

    plot_comparison_results(results, save_path=comparison_path)

    print("\n" + "=" * 60)
    print("STEP 10: Plot single qualitative episode metrics")
    print("=" * 60)

    ppo_pnls = np.array(results["ppo"]["pnls"])
    median_seed = int(np.argsort(np.abs(ppo_pnls - ppo_pnls.mean()))[0])
    print(f"\nRendering single-episode plot for seed {median_seed} "
          f"(closest to mean PnL ${ppo_pnls.mean():+.2f})...")

    representative_ep = run_ppo_episode(best_model, eval_env, seed=median_seed, deterministic=True)

    episode_path = None
    if SAVE_DIR:
        episode_path = str(SAVE_DIR / "episode_metrics.png")

    plot_episode_metrics(representative_ep, save_path=episode_path)

    inspect_result = inspect_policy(best_model, eval_env)

    policy_path = None
    if SAVE_DIR:
        policy_path = str(SAVE_DIR / "policy_inspection.png")

    plot_policy_inspection(inspect_result[0], save_path=policy_path)

    feature_path = None
    if SAVE_DIR:
        feature_path = str(SAVE_DIR / "feature_action_correlation.png")

    plot_feature_action_correlation(inspect_result[0], inspect_result[1], save_path=feature_path)

    print("\n" + "=" * 60)
    print("STEP 11: Dissertation Results Summary")
    print("=" * 60)

    initial_capital = ENV_CONFIG["initial_capital"]

    for label, key in [
        ("PPO Agent (full features)", "ppo"),
        ("Hold (full deployment)",    "hold"),
        ("Random Agent",              "random"),
        ("PPO Agent (no C++ feats)",  "ppo_no_cpp"),
    ]:
        m = results[key]["mean"]
        s = results[key]["std"]
        ret = (m / initial_capital) * 100
        print(f"  {label:<32}  ${m:>+8.2f} +/- ${s:.2f}  ({ret:>+.3f}%)")

    ppo_mean    = results["ppo"]["mean"]
    no_cpp_mean = results["ppo_no_cpp"]["mean"]
    ppo_std     = results["ppo"]["std"]
    delta       = ppo_mean - no_cpp_mean
    print(f"\n  C++ feature perturbation delta : {delta:+.2f}")
    if abs(delta) > ppo_std:
        print("  Interpretation : |delta| > 1σ — C++ features are informative.")
    else:
        print("  Interpretation : |delta| <= 1σ — market features may dominate.")
    print("=" * 60 + "\n")

# ========================
# MAIN
# ========================

def main():
    # run_extraction()
    # compile_cpp()
    # run_preprocessing()
    base_env, eval_env = run_environment()
    model, vec_env, eval_env = run_ppo_agent(base_env, eval_env)
    run_evaluation(model, vec_env, eval_env)


if __name__ == "__main__":
    main()