import os
import sys
import subprocess
from pathlib import Path
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dotenv import load_dotenv

from extract_data import (
    CodexClient,
    DEXDataFetcher,
    BulkExtractor,
    COMMON_POOLS
)

load_dotenv()

class RateLimiter:
    def __init__(self, delay):
        self.delay = delay
        self.lock = threading.Lock()
        self.last_call = 0.0

    def wait(self):
        with self.lock:
            now = time.time()
            elapsed = now - self.last_call

            if elapsed < self.delay:
                time.sleep(self.delay - elapsed)

            self.last_call = time.time()

# ========================
# CONFIG
# ========================

POOLS = [
    "USDC_ETH_005",
    "ETH_USDT_030",
    "WBTC_ETH_005",
    "WBTC_ETH_030",
    "WBTC_cbBTC_001"
]

RAW_DATA_DIR = Path("raw_data")
OUTPUT_DIR = Path("processed_data")
CPP_DIR = Path("preprocess_data")
CPP_SOURCE = CPP_DIR / "preprocess_data.cpp"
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

def extract_single_pool(pool_name, client, rate_limiter, start_timestamp, end_timestamp):
    print(f"\nExtracting: {pool_name}")

    pool_config = COMMON_POOLS[pool_name]

    fetcher = DEXDataFetcher(
        api_client=client,
        pool_config=pool_config,
    )

    # Wrap extractor to enforce global rate limit
    class RateLimitedExtractor(BulkExtractor):
        def _sleep(self):
            rate_limiter.wait()

    extractor = RateLimitedExtractor(
        fetcher=fetcher,
        rate_limit_delay=0  # disable internal delay
    )

    swaps_file = f"raw_data/{pool_name}_swaps.csv"
    extractor.extract_swaps(
        output_file=swaps_file,
        start_timestamp=start_timestamp,
        end_timestamp=end_timestamp
    )
    print(f"Extracted swaps for pool: {pool_name}")

    liquidity_file = f"raw_data/{pool_name}_liquidity.csv"
    extractor.extract_liquidity_events(
        output_file=liquidity_file,
        start_timestamp=start_timestamp,
        end_timestamp=end_timestamp
    )
    print(f"Extracted liquidity events for pool: {pool_name}")

    print(f"Done: {pool_name}")

def run_extraction():
    print("=" * 60)
    print("STEP 1: Parallel data extraction")
    print("=" * 60)

    api_key = fetch_api_key()
    client = CodexClient(api_key=api_key)

    pools = [
        ("USDC_ETH_005"),
        ("ETH_USDT_030"),
        ("WBTC_ETH_005"),
        ("WBTC_ETH_030"),
        ("WBTC_cbBTC_001")
    ]

    start_timestamp = 1774825200
    end_timestamp = int(time.time())

    rate_limiter = RateLimiter(delay=0.3)

    max_workers = min(4, len(pools))  # safe default

    print(f"\nUsing {max_workers} workers")

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [
            executor.submit(
                extract_single_pool,
                pool,
                client,
                rate_limiter,
                start_timestamp,
                end_timestamp
            )
            for pool in pools
        ]

        for future in as_completed(futures):
            try:
                future.result()
            except Exception as e:
                print(f"Extraction error: {e}")


# ========================
# COMPILATION
# ========================

def compile_cpp():
    print("\nChecking C++ preprocessor...")

    if not CPP_BINARY.exists():
        print("Binary not found. Compiling...")

        try:
            subprocess.run(
                [
                    "g++",
                    "-std=c++17",
                    "-O2",
                    "-Wall",
                    "-Wextra",
                    "-o",
                    str(CPP_BINARY),
                    str(CPP_SOURCE)
                ],
                check=True
            )
            print("Compilation successful")
        except subprocess.CalledProcessError:
            print("Compilation failed")
            sys.exit(1)
    else:
        print("Preprocessor binary exists")


# ========================
# PREPROCESSING
# ========================

def process_pool(pool):
    swaps_file = RAW_DATA_DIR / f"{pool}_swaps.csv"
    liquidity_file = RAW_DATA_DIR / f"{pool}_liquidity.csv"
    output_file = OUTPUT_DIR / f"{pool}_aggregated.csv"

    print(f"\nProcessing: {pool}")

    # File checks
    if not swaps_file.exists():
        print(f"  ❌ Missing swaps file: {swaps_file}")
        return "skipped"

    if not liquidity_file.exists():
        print(f"  ❌ Missing liquidity file: {liquidity_file}")
        return "skipped"

    # Line counts
    swaps_lines = sum(1 for _ in open(swaps_file))
    liquidity_lines = sum(1 for _ in open(liquidity_file))

    if swaps_lines <= 1 and liquidity_lines <= 1:
        print("  ⚠️  Both files empty, skipping")
        return "skipped"

    print(f"  Swaps: {swaps_lines}, Liquidity: {liquidity_lines}")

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
            print(f"  ✅ Success: {output_lines} rows")
            return "processed"
        else:
            print("  ❌ Output not created")
            return "failed"

    except subprocess.CalledProcessError:
        print("  ❌ Processing failed")
        return "failed"


def run_preprocessing():
    print("\n" + "=" * 60)
    print("STEP 2: Preprocessing data")
    print("=" * 60)

    OUTPUT_DIR.mkdir(exist_ok=True)

    if not RAW_DATA_DIR.exists():
        print(f"❌ Missing directory: {RAW_DATA_DIR}")
        sys.exit(1)

    processed = 0
    failed = 0
    skipped = 0

    for i, pool in enumerate(POOLS, 1):
        print(f"\n[{i}/{len(POOLS)}]")
        result = process_pool(pool)

        if result == "processed":
            processed += 1
        elif result == "failed":
            failed += 1
        else:
            skipped += 1

    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"✅ Processed: {processed}")
    print(f"❌ Failed: {failed}")
    print(f"⚠️  Skipped: {skipped}")

    if processed > 0:
        combine_outputs()


# ========================
# COMBINE OUTPUTS
# ========================

def combine_outputs():
    print("\nCombining outputs...")

    combined_file = OUTPUT_DIR / "all_pools_combined.csv"

    first_file = None
    for pool in POOLS:
        f = OUTPUT_DIR / f"{pool}_aggregated.csv"
        if f.exists():
            first_file = f
            break

    if not first_file:
        print("No files to combine")
        return

    with open(combined_file, "w") as outfile:
        # Write header
        with open(first_file, "r") as f:
            outfile.write(f.readline())

        # Append all data
        for pool in POOLS:
            f = OUTPUT_DIR / f"{pool}_aggregated.csv"
            if f.exists():
                with open(f, "r") as infile:
                    next(infile)  # skip header
                    for line in infile:
                        outfile.write(line)

    total_lines = sum(1 for _ in open(combined_file))
    print(f"✅ Combined file created: {combined_file}")
    print(f"   Total rows: {total_lines}")


# ========================
# MAIN
# ========================

def main():
    run_extraction()
    compile_cpp()
    run_preprocessing()


if __name__ == "__main__":
    main()