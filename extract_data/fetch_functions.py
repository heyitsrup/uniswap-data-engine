from typing import Dict, Optional
from .api_client import CodexClient
from .codex_queries import CodexQueries
from .config import PoolConfig, validate_pool_config
import time

class DEXDataFetcher:   
    def __init__(self, api_client: CodexClient, pool_config: PoolConfig):
        validate_pool_config(pool_config)
        
        self.client = api_client
        self.pool_config = pool_config
        self.queries = CodexQueries()
        
        print(f"Configured for:")
        print(f"\tNetwork: {pool_config.network} (ID: {pool_config.network_id})")
        print(f"\tDEX: {pool_config.dex_protocol}")
        print(f"\tPool: {pool_config.pool_address}")
        if pool_config.description:
            print(f"\tDescription: {pool_config.description}")
    
    def fetch_swaps_events(self, start_timestamp: int, end_timestamp: int = None, limit: int = 100, cursor: Optional[str] = None) -> Optional[Dict]:
        query = self.queries.get_swaps_events_query()
        variables = {
            "address": self.pool_config.pool_address,
            "networkId": self.pool_config.network_id,
            "limit": limit,
            "cursor": cursor,
            "fromTimestamp": start_timestamp,
            "toTimestamp": end_timestamp if end_timestamp is not None else int(time.time())
        }
        
        return self.client.execute_query(query, variables)
    
    def fetch_liquidity_events(self, start_timestamp: int, end_timestamp: int = None, limit: int = 100,
                              cursor: Optional[str] = None) -> Optional[Dict]:
        query = self.queries.get_liquidity_events_query()
        variables = {
            "address": self.pool_config.pool_address,
            "networkId": self.pool_config.network_id,
            "limit": limit,
            "cursor": cursor,
            "fromTimestamp": start_timestamp,
            "toTimestamp": end_timestamp if end_timestamp is not None else int(time.time())
        }
        
        return self.client.execute_query(query, variables)
    
    def fetch_pair_metadata(self) -> Optional[Dict]:
        query = self.queries.get_pair_metadata_query()
        variables = {
            "address": self.pool_config.pool_address,
            "networkId": self.pool_config.network_id
        }
        
        return self.client.execute_query(query, variables)