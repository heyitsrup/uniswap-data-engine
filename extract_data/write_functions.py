"""
CSV Writers for Codex API data
Handles writing data to CSV files with Codex response structure
"""

import csv
from typing import List, Dict
from decimal import Decimal, InvalidOperation

from extract_data.config import PoolConfig

class SwapCSVWriter:
    """Write swap data from Codex API to CSV files"""

    def __init__(self, filename: str, pool_config: PoolConfig):
        self.filename = filename
        self.pool_config = pool_config
        self.dec0 = Decimal(10 ** pool_config.token0_decimals)
        self.dec1 = Decimal(10 ** pool_config.token1_decimals)
        self.file = None
        self.writer = None

    def __enter__(self):
        self.file = open(self.filename, 'w', newline='', encoding='utf-8')
        self.writer = csv.writer(self.file)

        self.writer.writerow([
            "timestamp",
            "block_number",
            "transaction_hash",
            "log_index",
            "event_type",
            "event_display_type",
            "maker",
            "token0_address",
            "token1_address",
            "amount0",
            "amount1",
        ])

        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.file:
            self.file.close()

    def _safe_decimal(self, value: str) -> Decimal:
        """Safely convert string to Decimal"""
        try:
            return Decimal(value)
        except (InvalidOperation, TypeError):
            return Decimal(0)

    def write_batch(self, events: List[Dict]):
        for event in events:
            data = event.get('data', {})

            if data.get('type') != 'Swap':
                continue

            amount0_raw = self._safe_decimal(data.get('amount0'))
            amount1_raw = self._safe_decimal(data.get('amount1'))

            amount0 = amount0_raw / self.dec0
            amount1 = amount1_raw / self.dec1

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
                float(amount0),  # convert for CSV readability
                float(amount1),
            ]

            self.writer.writerow(row)


class LiquidityEventCSVWriter:
    """Write liquidity event data from Codex API to CSV files"""

    def __init__(self, filename: str, pool_config: PoolConfig = None):
        self.filename = filename
        self.pool_config = pool_config
        self.file = None
        self.writer = None

    def __enter__(self):
        """Context manager entry"""
        self.file = open(self.filename, 'w', newline='', encoding='utf-8')
        self.writer = csv.writer(self.file)

        # Write header
        header = [
            "timestamp",
            "block_number",
            "transaction_hash",
            "log_index",
            "event_type",
            "event_display_type",
            "maker",
            "token0_address",
            "token1_address",
            "amount0",
            "amount1",
            "amount0_shifted",
            "amount1_shifted",
            "tick_lower",
            "tick_upper",
        ]

        self.writer.writerow(header)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        if self.file:
            self.file.close()

    def write_batch(self, events: List[Dict]):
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
