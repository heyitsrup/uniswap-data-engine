import time
from .fetch_functions import DEXDataFetcher
from .write_functions import SwapCSVWriter, LiquidityEventCSVWriter


class BulkExtractor:
    """Extract data using timestamp range instead of record count"""

    def __init__(self, fetcher: DEXDataFetcher, rate_limit_delay: float = 0.5):
        self.fetcher = fetcher
        self.rate_limit_delay = rate_limit_delay

    def extract_swaps(self, output_file: str, start_timestamp: int, end_timestamp: int = None) -> int:
        print(f"Starting swap extraction")
        print(f"From timestamp: {start_timestamp}")
        print(f"To timestamp: {end_timestamp}")

        cursor = None
        total_extracted = 0

        with SwapCSVWriter(output_file, pool_config=self.fetcher.pool_config) as writer:
            while True:
                print(f"Fetching batch... (Total: {total_extracted:,})")

                result = self.fetcher.fetch_swaps_events(
                    limit=100,
                    cursor=cursor,
                    start_timestamp=start_timestamp,
                    end_timestamp=end_timestamp
                )

                if not result or 'data' not in result:
                    print(f"Failed to fetch data. Response: {result}")
                    break

                events_data = result['data'].get('getTokenEvents', {})
                items = events_data.get('items', [])

                if not items:
                    print("No more swaps available")
                    break

                # Optional: filter by end_timestamp
                if end_timestamp:
                    items = [i for i in items if i['timestamp'] <= end_timestamp]
                    if not items:
                        print("Reached end timestamp")
                        break

                writer.write_batch(items)

                swap_count = sum(
                    1 for item in items
                    if item.get('data', {}).get('type') == 'Swap'
                )
                total_extracted += swap_count

                cursor = events_data.get('cursor')

                if not cursor:
                    print("No more pages available")
                    break

                time.sleep(self.rate_limit_delay)

        print(f"\nCompleted! Extracted {total_extracted:,} swap records to {output_file}")
        return total_extracted

    def extract_liquidity_events(self, output_file: str, start_timestamp: int, end_timestamp: int = None) -> int:
        print(f"Starting liquidity events extraction")
        print(f"From timestamp: {start_timestamp}")
        print(f"To timestamp: {end_timestamp}")

        cursor = None
        total_extracted = 0

        with LiquidityEventCSVWriter(output_file, pool_config=self.fetcher.pool_config) as writer:
            while True:
                print(f"Fetching batch... (Total: {total_extracted:,})")

                result = self.fetcher.fetch_liquidity_events(
                    limit=100,
                    cursor=cursor,
                    start_timestamp=start_timestamp,
                    end_timestamp=end_timestamp
                )

                if not result or 'data' not in result:
                    print(f"Failed to fetch data. Response: {result}")
                    break

                events_data = result['data'].get('getTokenEvents', {})
                items = events_data.get('items', [])

                if not items:
                    print("No more events available")
                    break

                # Optional: filter by end_timestamp
                if end_timestamp:
                    items = [i for i in items if i['timestamp'] <= end_timestamp]
                    if not items:
                        print("Reached end timestamp")
                        break

                writer.write_batch(items)

                event_count = sum(
                    1 for item in items
                    if item.get('data', {}).get('type') in ['Mint', 'Burn']
                )
                total_extracted += event_count

                cursor = events_data.get('cursor')

                if not cursor:
                    print("No more pages available")
                    break

                time.sleep(self.rate_limit_delay)

        print(f"\nCompleted! Extracted {total_extracted:,} liquidity events to {output_file}")
        return total_extracted