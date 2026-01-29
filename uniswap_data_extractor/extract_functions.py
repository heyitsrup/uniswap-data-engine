"""
Bulk Data Extractors for Codex API
Handles pagination and bulk extraction of large datasets
"""

import time
from typing import Optional
from .fetch_functions import DEXDataFetcher
from .write_functions import SwapCSVWriter, LiquidityEventCSVWriter


class BulkExtractor:
    """Extract large amounts of data with pagination"""
    
    def __init__(self, fetcher: DEXDataFetcher, rate_limit_delay: float = 0.5):
        """
        Initialize bulk extractor
        
        Args:
            fetcher: Data fetcher instance (configured with pool)
            rate_limit_delay: Delay between requests in seconds
        """
        self.fetcher = fetcher
        self.rate_limit_delay = rate_limit_delay
    
    def extract_swaps(self, target_records: int, output_file: str) -> int:
        """
        Extract swap data in bulk from the configured pool
        
        Args:
            target_records: Target number of records to extract
            output_file: Output CSV filename
            
        Returns:
            Number of records extracted
        """
        pool_config = self.fetcher.pool_config
        print(f"Starting swap extraction")
        print(f"Target: {target_records:,} records")
        
        cursor = None
        total_extracted = 0
        
        with SwapCSVWriter(output_file, self.fetcher.include_enriched) as writer:
            while total_extracted < target_records:
                print(f"Fetching batch... (Total: {total_extracted:,}/{target_records:,})")
                
                result = self.fetcher.fetch_swaps(limit=100, cursor=cursor)
                
                if not result or 'data' not in result:
                    print(f"Failed to fetch data. Response: {result}")
                    break
                
                # Codex API returns data in getTokenEvents
                events_data = result['data'].get('getTokenEvents', {})
                items = events_data.get('items', [])
                
                if not items:
                    print("No more swaps available")
                    break
                
                # Write batch
                writer.write_batch(items)
                
                # Count only swap events
                swap_count = sum(1 for item in items if item.get('data', {}).get('type') == 'Swap')
                total_extracted += swap_count
                
                cursor = events_data.get('cursor')
                
                if not cursor:
                    print("No more pages available")
                    break
                
                # Rate limiting
                time.sleep(self.rate_limit_delay)
        
        print(f"\nCompleted! Extracted {total_extracted:,} swap records to {output_file}")
        return total_extracted
    
    def extract_liquidity_events(self, target_records: int, output_file: str) -> int:
        """
        Extract liquidity events in bulk from the configured pool
        
        Args:
            target_records: Target number of records to extract
            output_file: Output CSV filename
            
        Returns:
            Number of records extracted
        """
        pool_config = self.fetcher.pool_config
        print(f"Starting liquidity events extraction")
        print(f"Target: {target_records:,} records")
        
        cursor = None
        total_extracted = 0
        
        with LiquidityEventCSVWriter(output_file, self.fetcher.include_enriched) as writer:
            while total_extracted < target_records:
                print(f"Fetching batch... (Total: {total_extracted:,}/{target_records:,})")
                
                result = self.fetcher.fetch_liquidity_events(limit=100, cursor=cursor)
                
                if not result or 'data' not in result:
                    print(f"Failed to fetch data. Response: {result}")
                    break
                
                # Codex API returns data in getTokenEvents
                events_data = result['data'].get('getTokenEvents', {})
                items = events_data.get('items', [])
                
                if not items:
                    print("No more events available")
                    break
                
                # Write batch
                writer.write_batch(items)
                
                # Count only Mint and Burn events
                event_count = sum(1 for item in items 
                                if item.get('data', {}).get('type') in ['Mint', 'Burn'])
                total_extracted += event_count
                
                cursor = events_data.get('cursor')
                
                if not cursor:
                    print("No more pages available")
                    break
                
                # Rate limiting
                time.sleep(self.rate_limit_delay)
        
        print(f"\nCompleted! Extracted {total_extracted:,} liquidity events to {output_file}")
        return total_extracted