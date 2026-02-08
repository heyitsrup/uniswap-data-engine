"""
CSV Writers for Codex API data
Handles writing data to CSV files with Codex response structure
"""

import csv
from typing import List, Dict


class SwapCSVWriter:
    """Write swap data from Codex API to CSV files"""
    
    def __init__(self, filename: str, include_enriched: bool = True):
        """
        Initialize swap CSV writer
        
        Args:
            filename: Output CSV filename
            include_enriched: Include USD and price columns
        """
        self.filename = filename
        self.include_enriched = include_enriched
        self.file = None
        self.writer = None
    
    def __enter__(self):
        """Context manager entry"""
        self.file = open(self.filename, 'w', newline='', encoding='utf-8')
        self.writer = csv.writer(self.file)
        
        # Write header
        header = [
            'timestamp', 'block_number', 'transaction_hash', 'log_index',
            'event_type', 'event_display_type',
            'maker', 'token0_address', 'token1_address',
            'amount0', 'amount1',
            'amount0_in', 'amount0_out', 'amount1_in', 'amount1_out',
            'amount_non_liquidity_token'
        ]
        
        if self.include_enriched:
            header.extend([
                'price_usd', 'price_usd_total',
                'price_base_token', 'price_base_token_total',
                'token0_swap_value_usd', 'token1_swap_value_usd'
            ])
        
        self.writer.writerow(header)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        if self.file:
            self.file.close()
    
    def write_batch(self, events: List[Dict]):
        """
        Write a batch of swap events to CSV
        
        Args:
            events: List of event dictionaries from Codex API
        """
        for event in events:
            # Extract swap data from the nested structure
            data = event.get('data', {})
            
            # Only process if it's a swap event
            if data.get('type') != 'Swap':
                continue
            
            row = [
                event.get('timestamp'),
                event.get('blockNumber'),
                event.get('transactionHash'),
                event.get('logIndex'),
                event.get('eventType'),
                event.get('eventDisplayType'),
                event.get('maker'),
                event.get('token0Address'),
                event.get('token1Address'),
                data.get('amount0'),
                data.get('amount1'),
                data.get('amount0In'),
                data.get('amount0Out'),
                data.get('amount1In'),
                data.get('amount1Out'),
                data.get('amountNonLiquidityToken')
            ]
            
            if self.include_enriched:
                row.extend([
                    data.get('priceUsd'),
                    data.get('priceUsdTotal'),
                    data.get('priceBaseToken'),
                    data.get('priceBaseTokenTotal'),
                    event.get('token0SwapValueUsd'),
                    event.get('token1SwapValueUsd')
                ])
            
            self.writer.writerow(row)


class LiquidityEventCSVWriter:
    """Write liquidity event data from Codex API to CSV files"""
    
    def __init__(self, filename: str, include_enriched: bool = True):
        """
        Initialize liquidity event CSV writer
        
        Args:
            filename: Output CSV filename
            include_enriched: Include USD columns (minimal for liquidity events)
        """
        self.filename = filename
        self.include_enriched = include_enriched
        self.file = None
        self.writer = None
    
    def __enter__(self):
        """Context manager entry"""
        self.file = open(self.filename, 'w', newline='', encoding='utf-8')
        self.writer = csv.writer(self.file)
        
        # Write header
        header = [
            'timestamp', 'block_number', 'transaction_hash', 'log_index',
            'event_type', 'event_display_type',
            'maker', 'token0_address', 'token1_address',
            'amount0', 'amount1',
            'amount0_shifted', 'amount1_shifted',
            'tick_lower', 'tick_upper'
        ]
        
        self.writer.writerow(header)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        if self.file:
            self.file.close()
    
    def write_batch(self, events: List[Dict]):
        """
        Write a batch of liquidity events to CSV
        
        Args:
            events: List of event dictionaries from Codex API
        """
        for event in events:
            # Extract liquidity event data from the nested structure
            data = event.get('data', {})
            
            # Only process Mint and Burn events
            event_type = data.get('type')
            if event_type not in ['Mint', 'Burn']:
                continue
            
            row = [
                event.get('timestamp'),
                event.get('blockNumber'),
                event.get('transactionHash'),
                event.get('logIndex'),
                event.get('eventType'),
                event.get('eventDisplayType'),
                event.get('maker'),
                event.get('token0Address'),
                event.get('token1Address'),
                data.get('amount0'),
                data.get('amount1'),
                data.get('amount0Shifted'),
                data.get('amount1Shifted'),
                data.get('tickLower'),
                data.get('tickUpper')
            ]
            
            self.writer.writerow(row)