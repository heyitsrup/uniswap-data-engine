"""
Example usage with EXPLICIT blockchain and DEX protocol specification
"""

import os

from matplotlib.pylab import rint
from uniswap_data_extractor import (
    CodexClient,
    DEXDataFetcher,
    BulkExtractor,
    COMMON_POOLS
)


def main():
    api_key = os.getenv('CODEX_API_KEY')
    if not api_key:
        print("ERROR: Please set CODEX_API_KEY environment variable")
        print("\nGet API key from: https://dashboard.codex.io/dashboard/api-keys")
        print("Then: export CODEX_API_KEY='your-api-key-here'")
        return
    
    # Define multiple pools to extract
    pools_to_extract = [
        ("OMIKAMI_USDC_030", 1000),
        ("WISE_ETH_030", 1000),
        ("ETH_USDT_030", 1000),
        ("WBTC_ETH_030", 1000),
        ("USDC_ETH_005", 1000),
        ("WBTC_USDC_030", 1000),
        ("WBTC_USDC_030", 1000),
        ("WHITE_ETH_001", 1000),
        ("WBTC_USDT_030", 1000),
        ("USDC_ETH_030", 1000),
        ("LINK_ETH_030", 1000),
        ("WBTC_cbBTC_001", 1000),
        ("PEPE_ETH_030", 1000),
    ]
    
    client = CodexClient(api_key)
    include_enriched = False
    
    for pool_name, target_records in pools_to_extract:
        print(f"\n{'=' * 60}")
        print(f"Extracting: {pool_name}")
        print('=' * 60)
        
        pool_config = COMMON_POOLS[pool_name]

        print("=" * 60)
        print("DEX Data Extractor")
        print("=" * 60)
        fetcher = DEXDataFetcher(
            api_client=client, 
            pool_config=pool_config, 
            include_enriched=include_enriched
        )
        extractor = BulkExtractor(
            fetcher=fetcher, 
            rate_limit_delay=0.5
        )
        
        # Extract swaps
        swaps_file = f"{pool_name}_swaps.csv"
        extractor.extract_swaps(
            target_records=target_records,
            output_file=swaps_file
        )
        print(f"Extracted swaps for pool: {pool_name}")

        # Extract liquidity events
        liquidity_file = f"{pool_name}_liquidity.csv"
        extractor.extract_liquidity_events(
            target_records=target_records,
            output_file=liquidity_file
        )
        print(f"Extracted liquidity events for pool: {pool_name}")

if __name__ == "__main__":
    main()