import os
from time import time
from dotenv import load_dotenv
from extract_data import (
    CodexClient,
    DEXDataFetcher,
    BulkExtractor,
    COMMON_POOLS
)

load_dotenv()

def main():
    api_key = os.getenv('CODEX_API_KEY')
    if not api_key:
        print("ERROR: Please set CODEX_API_KEY environment variable")
        print("\nGet API key from: https://dashboard.codex.io/dashboard/api-keys")
        print("Then: update or create .env with CODEX_API_KEY={your-api-key-here}")
        return
    
    # Define multiple pools to extract
    pools_to_extract = [
        ("USDC_ETH_005"),
        ("ETH_USDT_030"),
        ("WBTC_ETH_005"),
        ("WBTC_ETH_030"),
        ("WBTC_cbBTC_001")
    ]

    start_timestamp = 1774825200  
    end_timestamp = int(time.time())
    
    client = CodexClient(api_key)
    
    for pool_name in pools_to_extract:
        print(start_timestamp)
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
        )
        extractor = BulkExtractor(
            fetcher=fetcher, 
            rate_limit_delay=0.5
        )
        
        # Extract swaps
        swaps_file = f"raw_data/{pool_name}_swaps.csv"
        extractor.extract_swaps(
            output_file=swaps_file,
            start_timestamp=start_timestamp,
            end_timestamp=end_timestamp
        )
        print(f"Extracted swaps for pool: {pool_name}")

        # Extract liquidity events
        liquidity_file = f"raw_data/{pool_name}_liquidity.csv"
        extractor.extract_liquidity_events(
            output_file=liquidity_file,
            start_timestamp=start_timestamp,
            end_timestamp=end_timestamp
        )
        print(f"Extracted liquidity events for pool: {pool_name}")

if __name__ == "__main__":
    main()