#!/usr/bin/env python3
"""
Verify raw_data directory structure for Uniswap V3 preprocessing.
Checks that all required CSV files exist and have proper format.
"""

import os
import sys
from pathlib import Path

# Pool names from your extraction
POOLS = [
    # "OMIKAMI_USDC_030",
    "WISE_ETH_030",
    "ETH_USDT_030",
    "WBTC_ETH_030",
    "USDC_ETH_005",
    "WBTC_USDC_030",
    # "WHITE_ETH_001",
    "WBTC_USDT_030",
    "USDC_ETH_030",
    "LINK_ETH_030",
    "WBTC_cbBTC_001",
    # "PEPE_ETH_030",
]

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DATA_DIR = BASE_DIR / "raw_data"


def check_file_exists(filepath):
    """Check if file exists and return its size."""
    if not os.path.exists(filepath):
        return False, 0
    return True, os.path.getsize(filepath)


def count_lines(filepath):
    """Count lines in a file."""
    try:
        with open(filepath, 'r') as f:
            return sum(1 for _ in f)
    except:
        return 0


def verify_csv_header(filepath, expected_columns):
    """Verify CSV has correct header."""
    try:
        with open(filepath, 'r') as f:
            header = f.readline().strip()
            return len(header.split(',')) >= expected_columns
    except:
        return False


def main():
    print("=" * 70)
    print("Uniswap V3 Raw Data Directory Verification")
    print("=" * 70)
    
    # Check if raw_data directory exists
    if not RAW_DATA_DIR.exists():
        print(f"\n❌ ERROR: '{RAW_DATA_DIR}' directory not found!")
        print(f"\nPlease create the directory structure:")
        print(f"  mkdir {RAW_DATA_DIR}")
        print(f"\nAnd place your CSV files in it:")
        for pool in POOLS:
            print(f"  {RAW_DATA_DIR}/{pool}_swaps.csv")
            print(f"  {RAW_DATA_DIR}/{pool}_liquidity.csv")
        sys.exit(1)
    
    print(f"\n✓ Directory '{RAW_DATA_DIR}' exists\n")
    
    # Check each pool
    pools_ok = 0
    pools_missing = 0
    pools_incomplete = 0
    
    print(f"Checking {len(POOLS)} pools...\n")
    print(f"{'Pool Name':<25} {'Swaps':<15} {'Liquidity':<15} {'Status'}")
    print("-" * 70)
    
    for pool in POOLS:
        swaps_file = RAW_DATA_DIR / f"{pool}_swaps.csv"
        liquidity_file = RAW_DATA_DIR / f"{pool}_liquidity.csv"

        
        swaps_exists, swaps_size = check_file_exists(swaps_file)
        liquidity_exists, liquidity_size = check_file_exists(liquidity_file)
        
        swaps_lines = count_lines(swaps_file) if swaps_exists else 0
        liquidity_lines = count_lines(liquidity_file) if liquidity_exists else 0
        
        swaps_status = f"{swaps_lines:,} rows" if swaps_exists else "MISSING"
        liquidity_status = f"{liquidity_lines:,} rows" if liquidity_exists else "MISSING"
        
        if swaps_exists and liquidity_exists:
            if swaps_lines > 1 and liquidity_lines > 1:
                status = "✓ OK"
                pools_ok += 1
            else:
                status = "⚠ EMPTY"
                pools_incomplete += 1
        else:
            status = "✗ MISSING"
            pools_missing += 1
        
        print(f"{pool:<25} {swaps_status:<15} {liquidity_status:<15} {status}")
    
    # Summary
    print("\n" + "=" * 70)
    print("Summary")
    print("=" * 70)
    print(f"✓ Complete pools:     {pools_ok}")
    print(f"⚠ Incomplete pools:   {pools_incomplete}")
    print(f"✗ Missing pools:      {pools_missing}")
    print(f"Total pools:          {len(POOLS)}")
    
    # Expected file format info
    print("\n" + "=" * 70)
    print("Expected CSV Format")
    print("=" * 70)
    print("\nSwaps CSV (16 columns):")
    print("  timestamp, block_number, transaction_hash, log_index, event_type,")
    print("  event_display_type, maker, token0_address, token1_address,")
    print("  amount0, amount1, amount0_in, amount0_out, amount1_in,")
    print("  amount1_out, amount_non_liquidity_token")
    
    print("\nLiquidity CSV (15 columns):")
    print("  timestamp, block_number, transaction_hash, log_index, event_type,")
    print("  event_display_type, maker, token0_address, token1_address,")
    print("  amount0, amount1, amount0_shifted, amount1_shifted,")
    print("  tick_lower, tick_upper")
    
    # Check sample files if they exist
    print("\n" + "=" * 70)
    print("Validation Checks")
    print("=" * 70)
    
    sample_checked = 0
    sample_valid = 0
    
    for pool in POOLS[:3]:  # Check first 3 pools
        swaps_file = os.path.join(RAW_DATA_DIR, f"{pool}_swaps.csv")
        liquidity_file = os.path.join(RAW_DATA_DIR, f"{pool}_liquidity.csv")
        
        if os.path.exists(swaps_file):
            if verify_csv_header(swaps_file, 16):
                print(f"✓ {pool}_swaps.csv has correct format (16+ columns)")
                sample_valid += 1
            else:
                print(f"✗ {pool}_swaps.csv may have incorrect format")
            sample_checked += 1
        
        if os.path.exists(liquidity_file):
            if verify_csv_header(liquidity_file, 15):
                print(f"✓ {pool}_liquidity.csv has correct format (15+ columns)")
                sample_valid += 1
            else:
                print(f"✗ {pool}_liquidity.csv may have incorrect format")
            sample_checked += 1
    
    if sample_checked > 0:
        print(f"\nValidated {sample_valid}/{sample_checked} sample files")
    
    # Next steps
    print("\n" + "=" * 70)
    print("Next Steps")
    print("=" * 70)
    
    if pools_ok == len(POOLS):
        print("✓ All pools ready for processing!")
        print("\nRun the batch processor:")
        print("  ./run.sh")
        print("\nOr with custom window size (e.g., 15 minutes):")
        print("  ./run.sh 900")
    elif pools_ok > 0:
        print(f"⚠ {pools_ok} pools ready, {pools_missing + pools_incomplete} need attention")
        print("\nYou can process available pools:")
        print("  ./run.sh")
    else:
        print("✗ No pools ready for processing")
        print("\nPlease add CSV files to the raw_data directory")
    
    print("\n")
    
    # Return exit code
    if pools_ok > 0:
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()