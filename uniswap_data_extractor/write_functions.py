"""
CSV Writers for Uniswap V3 data
Handles writing data to CSV files
"""

import csv
from typing import List, Dict
from datetime import datetime


class SwapCSVWriter:
    """Write swap data to CSV files"""
    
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
            'timestamp', 'block_number', 'transaction_hash',
            'token0_address', 'token0_symbol',
            'token1_address', 'token1_symbol',
            'amount0', 'amount1',
            'sender', 'recipient'
        ]
        
        if self.include_enriched:
            header.extend(['amount_usd', 'price_usd', 'price0', 'price1'])
        
        self.writer.writerow(header)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        if self.file:
            self.file.close()
    
    def write_batch(self, swaps: List[Dict]):
        """
        Write a batch of swaps to CSV
        
        Args:
            swaps: List of swap dictionaries
        """
        for swap in swaps:
            row = [
                swap['timestamp'],
                swap['blockNumber'],
                swap['transactionHash'],
                swap['token0']['address'],
                swap['token0']['symbol'],
                swap['token1']['address'],
                swap['token1']['symbol'],
                swap['amount0'],
                swap['amount1'],
                swap['sender'],
                swap['recipient']
            ]
            
            if self.include_enriched:
                row.extend([
                    swap.get('amountUsd'),
                    swap.get('priceUsd'),
                    swap.get('price0'),
                    swap.get('price1')
                ])
            
            self.writer.writerow(row)


class LiquidityEventCSVWriter:
    """Write liquidity event data to CSV files"""
    
    def __init__(self, filename: str, include_enriched: bool = True):
        """
        Initialize liquidity event CSV writer
        
        Args:
            filename: Output CSV filename
            include_enriched: Include USD columns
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
            'timestamp', 'block_number', 'transaction_hash', 'event_type',
            'token0_address', 'token0_symbol',
            'token1_address', 'token1_symbol',
            'amount0', 'amount1',
            'sender', 'owner',
            'liquidity', 'tick_lower', 'tick_upper'
        ]
        
        if self.include_enriched:
            header.append('amount_usd')
        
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
            events: List of event dictionaries
        """
        for event in events:
            row = [
                event['timestamp'],
                event['blockNumber'],
                event['transactionHash'],
                event['eventType'],
                event['token0']['address'],
                event['token0']['symbol'],
                event['token1']['address'],
                event['token1']['symbol'],
                event['amount0'],
                event['amount1'],
                event['sender'],
                event.get('owner'),
                event.get('liquidity'),
                event.get('tickLower'),
                event.get('tickUpper')
            ]
            
            if self.include_enriched:
                row.append(event.get('amountUsd'))
            
            self.writer.writerow(row)