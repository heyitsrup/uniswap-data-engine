"""
Example usage with EXPLICIT blockchain and DEX protocol specification
"""

import os
from uniswap_data_extractor import (
    DefinedFiClient,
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
    api_key = os.getenv('DEFINED_FI_API_KEY')
    if not api_key:
        print("ERROR: Please set DEFINED_FI_API_KEY environment variable")
        print("\nGet API key from: https://www.defined.fi/")
        print("Then: export DEFINED_FI_API_KEY='your-api-key-here'")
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
    
    client = DefinedFiClient(api_key)
    fetcher = DEXDataFetcher(
        api_client=client,
        pool_config=pool_config,
        include_enriched=include_enriched
    )
    extractor = BulkExtractor(fetcher, rate_limit_delay=0.5)
    
    print(f"Data mode: {'ENRICHED (USD/prices)' if include_enriched else 'RAW (blockchain only)'}")
    print()
    
    # 5. Set extraction parameters
    target_records = 10000  # Change to 500000 for full extraction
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
    
    # 8. Get pool info (optional)
    print("-" * 60)
    pool_stats = fetcher.fetch_pool_stats()
    if pool_stats and 'data' in pool_stats:
        pool_data = pool_stats['data'].get('getPoolByAddress')
        if pool_data:
            print("Current Pool Statistics:")
            print(f"  Token0: {pool_data['token0']['symbol']}")
            print(f"  Token1: {pool_data['token1']['symbol']}")
            print(f"  Reserve USD: ${float(pool_data['reserveUsd']):,.2f}")
            print(f"  24h Volume: ${float(pool_data['volumeUsd24h']):,.2f}")
            print(f"  Fee Tier: {pool_data['feeTier']}")
            print(f"  Liquidity: {pool_data['liquidity']}")
    
    print()
    print("=" * 60)
    print("Extraction complete!")
    print(f"Files created: {swaps_file}, {liquidity_file}")
    print("=" * 60)


def example_multiple_pools():
    """Example: Extract from multiple pools"""
    
    api_key = os.getenv('DEFINED_FI_API_KEY')
    if not api_key:
        return
    
    # Define multiple pools to extract
    pools_to_extract = [
        ("USDC_ETH_005", 10000),
        ("USDC_ETH_030", 10000),
        ("WBTC_ETH_030", 10000),
    ]
    
    client = DefinedFiClient(api_key)
    
    for pool_name, target in pools_to_extract:
        print(f"\n{'=' * 60}")
        print(f"Extracting: {pool_name}")
        print('=' * 60)
        
        pool_config = COMMON_POOLS[pool_name]
        fetcher = DEXDataFetcher(client, pool_config, include_enriched=False)
        extractor = BulkExtractor(fetcher)
        
        # Extract swaps
        output_file = f"{pool_name}_swaps.csv"
        extractor.extract_swaps(target, output_file)


if __name__ == "__main__":
    # Run main example
    main()
    
    # Uncomment to run multi-pool example
    # example_multiple_pools()