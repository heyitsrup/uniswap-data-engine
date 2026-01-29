"""
Example usage with EXPLICIT blockchain and DEX protocol specification
"""

import os

from matplotlib.pylab import rint
from uniswap_data_extractor import (
    CodexClient,
    DEXDataFetcher,
    BulkExtractor,
    PoolConfig,
    Network,
    DEXProtocol,
    COMMON_POOLS
)


def main():
    """
    Example: Extract data with explicit blockchain and DEX specification
    """
    
    # 1. Get API key
    api_key = os.getenv('CODEX_API_KEY')
    if not api_key:
        print("ERROR: Please set CODEX_API_KEY environment variable")
        print("\nGet API key from: https://dashboard.codex.io/dashboard/api-keys")
        print("Then: export CODEX_API_KEY='your-api-key-here'")
        return
    
    # 2. EXPLICITLY configure blockchain and DEX protocol
    
    # Option A: Use pre-configured common pool
    pool_config = COMMON_POOLS["USDC_ETH_005"]
    
    # Option B: Create custom configuration
    # pool_config = PoolConfig(
    #     pool_address="0x88e6a0c2ddd26feeb64f039a2c41296fcb3f5640",
    #     network=Network.ETHEREUM,           # Explicitly: Ethereum mainnet
    #     dex_protocol=DEXProtocol.UNISWAP_V3, # Explicitly: Uniswap V3
    #     description="USDC/ETH 0.05% pool"
    # )
    
    # Option C: Query different DEX on different chain
    # pool_config = PoolConfig(
    #     pool_address="0x...",  # SushiSwap pool address
    #     network=Network.POLYGON,
    #     dex_protocol=DEXProtocol.SUSHISWAP,
    #     description="Custom pool on Polygon"
    # )
    
    # 3. Choose data mode
    include_enriched = False  # True = with USD/prices, False = raw blockchain data
    
    # 4. Initialize components
    print("=" * 60)
    print("DEX Data Extractor")
    print("=" * 60)
    
    client = CodexClient(api_key)
    fetcher = DEXDataFetcher(
        api_client=client,
        pool_config=pool_config,
        include_enriched=include_enriched
    )
    extractor = BulkExtractor(fetcher, rate_limit_delay=0.5)
    
    print(f"Data mode: {'ENRICHED (USD/prices)' if include_enriched else 'RAW (blockchain only)'}")
    print()
    
    # 5. Set extraction parameters
    target_records = 50  # Change to 500000 for full extraction
    print(f"Target records: {target_records:,}")
    print()
    
    # 6. Extract swaps
    print("-" * 60)
    swaps_file = "swaps_enriched.csv" if include_enriched else "swaps_raw.csv"
    extractor.extract_swaps(
        target_records=target_records,
        output_file=swaps_file
    )
    print()
    
    # 7. Extract liquidity events
    print("-" * 60)
    liquidity_file = "liquidity_enriched.csv" if include_enriched else "liquidity_raw.csv"
    extractor.extract_liquidity_events(
        target_records=target_records,
        output_file=liquidity_file
    )
    print()
    
    # # 8. Get pool info (optional)
    # print("-" * 60)
    # pair_metadata = fetcher.fetch_pair_metadata()
    # if pair_metadata and 'data' in pair_metadata:
    #     filter_pairs = pair_metadata['data'].get('filterPairs', {})
    #     pairs = filter_pairs.get('results', [])
    #     if pairs:
    #         pair = pairs[0]
    #         print("Current Pair Metadata:")
    #         print(f"  Address: {pair.get('address')}")
    #         print(f"  Network ID: {pair.get('networkId')}")
    #         print(f"  Liquidity: {pair.get('liquidity')}")
    #         print(f"  Price: {pair.get('price')}")
    #         print(f"  24h Volume: {pair.get('volume24')}")
    #         print(f"  Fee: {pair.get('fee')}")
    
    print()
    print("=" * 60)
    print("Extraction complete!")
    print(f"Files created: {swaps_file}, {liquidity_file}")
    print("=" * 60)


def example_multiple_pools():
    """Example: Extract from multiple pools"""
    
    api_key = os.getenv('CODEX_API_KEY')
    if not api_key:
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
        ("ETH_USDC_030", 1000),
        ("LINK_ETH_030", 1000),
        ("WBTC_cbBTC_001", 1000),
        ("PEPE_ETH_030", 1000),
    ]
    
    client = CodexClient(api_key)
    include_enriched = False
    target_records = 50
    
    for pool_name, target in pools_to_extract:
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
    # Run main example
    # main()
    
    # Uncomment to run multi-pool example
    example_multiple_pools()