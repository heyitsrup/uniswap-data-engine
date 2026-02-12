"""
CSV Writers for Codex API data
Handles writing data to CSV files with Codex response structure
"""

import csv
from typing import List, Dict
class SwapCSVWriter:
    """Write swap data from Codex API to CSV files"""

    def __init__(self, filename: str):
        self.filename = filename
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
            # "amount0_in",
            # "amount0_out",
            # "amount1_in",
            # "amount1_out",
            # "amount_non_liquidity_token",
            # "price_usd",
            # "price_usd_total",
            # "price_base_token",
            # "price_base_token_total"
        ]

        self.writer.writerow(header)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        if self.file:
            self.file.close()

    def write_batch(self, events: List[Dict]):
        for event in events:
            # Extract swap data from the nested structure
            data = event.get('data', {})

            # Only process if it's a swap event
            event_type = data.get('type')
            if event_type != 'Swap':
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
                # data.get('amount0In'),
                # data.get('amount0Out'),
                # data.get('amount1In'),
                # data.get('amount1Out'),
                # data.get('amountNonLiquidityToken'),
                # data.get('priceUsd'),
                # data.get('priceUsdTotal'),
                # data.get('priceBaseToken'),
                # data.get('priceBaseTokenTotal')
            ]

            self.writer.writerow(row)


class LiquidityEventCSVWriter:
    """Write liquidity event data from Codex API to CSV files"""

    def __init__(self, filename: str):
        self.filename = filename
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
