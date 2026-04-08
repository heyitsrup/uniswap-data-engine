import os
import sys
from pathlib import Path
import time
from dotenv import load_dotenv

from extract_data import (
    CodexClient,
    DEXDataFetcher,
    BulkExtractor,
    PoolConfig
)

load_dotenv()

# ========================
# CONFIG
# ========================

POOL_TO_EXTRACT = PoolConfig(
    pool_name="USDC_ETH_005",
    pool_address="0x88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640",
    token0_decimals = 6,  # USDC
    token1_decimals = 18, # ETH
    network="Ethereum Mainnet",
    network_id=1,
    dex_protocol="Uniswap V3",
    description="USDC/ETH 0.05% fee tier"
)

RAW_DATA_DIR = Path("raw_data")
OUTPUT_DIR = Path("processed_data")
CPP_DIR = Path("preprocess_data")
CPP_BINARY = CPP_DIR / "preprocess_data"

WINDOW_SIZE = 900

# ========================
# EXTRACTION
# ========================

def fetch_api_key():
    api_key = os.getenv("CODEX_API_KEY")
    if not api_key:
        print("Missing CODEX_API_KEY")
        print("\nGet API key from: https://dashboard.codex.io/dashboard/api-keys")
        print("Then: update or create .env with CODEX_API_KEY={your-api-key-here}")
        sys.exit(1)
    return api_key

def extract_single_pool(client, start_timestamp, end_timestamp):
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

    start_timestamp = 1774825200
    end_timestamp = int(time.time())

    extract_single_pool(client, start_timestamp, end_timestamp)


# ========================
# COMPILATION
# ========================

import subprocess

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
                    *[str(f) for f in source_files]  # Convert Path objects to strings
                ],
                check=True,
                stderr=subprocess.PIPE,  # Capture compiler errors
                text=True
            )
            print("Compilation successful")

        except subprocess.CalledProcessError as e:
            print("Compilation failed")
            print(e.stderr)  # Print the actual compiler error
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

    # File checks
    if not swaps_file.exists():
        return f"Missing swaps file: {swaps_file}"
    if not liquidity_file.exists():
        return f"Missing liquidity file: {liquidity_file}"

    # Line counts
    swaps_lines = sum(1 for _ in open(swaps_file))
    liquidity_lines = sum(1 for _ in open(liquidity_file))

    if swaps_lines <= 1 and liquidity_lines <= 1:
        return "Both files empty, skipping"

    # Run C++ binary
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
    print("STEP 2: Preprocessing data")
    print("=" * 60)

    OUTPUT_DIR.mkdir(exist_ok=True)

    if not RAW_DATA_DIR.exists():
        print(f"Missing directory: {RAW_DATA_DIR}")
        sys.exit(1)

    compile_cpp()
    process_pool()

    print("\n" + "=" * 60)

#
# Environment 
# 

from gym_environment import (
    AMMEnvironment,
    compliance_checks,
    ENV_CONFIG
)
import numpy as np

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
    print("STEP 1: Check data path")
    print("=" * 60)

    data_path = OUTPUT_DIR / f"{POOL_TO_EXTRACT.pool_name}_aggregated.csv"
    check_data(data_path)

    print("\n" + "=" * 60)
    print("STEP 2: Initialize environment")
    print("=" * 60)

    env = init_env(data_path)

    obs_space = env.observation_space
    act_space = env.action_space
    state_dim = obs_space.shape[0]

    print(f"Observation space: {obs_space}  (shape={obs_space.shape})")
    print(f"Action space: {act_space}  (n={act_space.n})")
    print(f"State dimension: {state_dim}")

    print("\n" + "=" * 60)
    print("STEP 3: Run compliance checks")
    print("=" * 60) 

    compliance_checks(env, obs_space=obs_space, act_space=act_space)

# ========================
# MAIN
# ========================

def main():
    run_extraction()
    compile_cpp()
    run_preprocessing()
    run_environment()


if __name__ == "__main__":
    main()