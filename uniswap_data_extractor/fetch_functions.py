"""
Data Fetchers for DEX pools using Codex API
High-level functions to fetch swaps, liquidity events, and pool stats
"""

from typing import Dict, Optional
from .api_client import CodexClient
from .codex_queries import CodexQueries
from .config import PoolConfig, validate_pool_config, get_network_name, get_dex_name


class DEXDataFetcher:
    """High-level data fetcher for DEX pools using Codex API"""
    
    def __init__(self, api_client: CodexClient, pool_config: PoolConfig, 
                 include_enriched: bool = True):
        """
        Initialize data fetcher with explicit blockchain and DEX specification
        
        Args:
            api_client: Configured API client
            pool_config: Pool configuration (address, network, DEX protocol)
            include_enriched: Include USD values and calculated prices
        """
        validate_pool_config(pool_config)
        
        self.client = api_client
        self.pool_config = pool_config
        self.include_enriched = include_enriched
        self.queries = CodexQueries()
        
        print(f"Configured for:")
        print(f"  Network: {get_network_name(pool_config.network)} (ID: {pool_config.network.value})")
        print(f"  DEX: {get_dex_name(pool_config.dex_protocol)}")
        print(f"  Pool: {pool_config.pool_address}")
        if pool_config.description:
            print(f"  Description: {pool_config.description}")
    
    def fetch_swaps(self, limit: int = 100, cursor: Optional[str] = None) -> Optional[Dict]:
        """
        Fetch swap transactions from the configured pool
        
        Args:
            limit: Number of records per request (max 100)
            cursor: Pagination cursor
            
        Returns:
            API response with swaps data
        """
        query = self.queries.get_swaps_only_query(self.include_enriched)
        variables = {
            "address": self.pool_config.pool_address,
            "networkId": self.pool_config.network.value,
            "limit": limit,
            "cursor": cursor
        }
        
        return self.client.execute_query(query, variables)
    
    def fetch_liquidity_events(self, limit: int = 100,
                              cursor: Optional[str] = None) -> Optional[Dict]:
        """
        Fetch liquidity events (mints and burns) from the configured pool
        
        Args:
            limit: Number of records per request (max 100)
            cursor: Pagination cursor
            
        Returns:
            API response with liquidity events
        """
        query = self.queries.get_liquidity_events_query(self.include_enriched)
        variables = {
            "address": self.pool_config.pool_address,
            "networkId": self.pool_config.network.value,
            "limit": limit,
            "cursor": cursor
        }
        
        return self.client.execute_query(query, variables)
    
    def fetch_pair_metadata(self) -> Optional[Dict]:
        """
        Fetch current pair/pool metadata and statistics from the configured pool
        
        Returns:
            API response with pair metadata
        """
        query = self.queries.get_pair_metadata_query()
        variables = {
            "address": self.pool_config.pool_address,
            "networkId": self.pool_config.network.value
        }
        
        return self.client.execute_query(query, variables)