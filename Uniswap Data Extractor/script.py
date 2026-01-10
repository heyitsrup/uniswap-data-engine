"""
Uniswap V3 Data Pipeline for RL Training
Collects, pre-processes, and aligns AMM trading data for sequential RL models

Features:
- Comprehensive data collection (swaps, mints, burns, pool states)
- Time-aligned indexing by pool and time window
- Reserve tracking at each block/time interval
- Sequential data structure for RL training
"""

import requests
import json
import time
import csv
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from collections import defaultdict
import argparse
from pathlib import Path


class UniswapDataExtractor:
    def __init__(self, api_key: Optional[str] = None):
        """Initialize with Defined.fi API or The Graph"""
        self.base_url = "https://api.defined.fi/v1/evm"
        self.graph_url = f"https://gateway.thegraph.com/api/{api_key}/subgraphs/id/5zvR82QoaXYFyDEKLZ9t6v9adgnptxYpKpSbxtgVENFV"
        self.headers = {'Content-Type': 'application/json'}
        if api_key:
            self.headers['Authorization'] = f'Bearer {api_key}'
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        
    def collect_comprehensive_pool_data(self, pool_address: str, network_id: int = 1,
                                       start_time: Optional[int] = None,
                                       end_time: Optional[int] = None,
                                       max_records: int = 500000) -> Dict:
        """
        Collect all data types for a specific pool
        Returns: Dict with swaps, mints, burns, and pool snapshots
        """
        print(f"\n{'='*70}")
        print(f"COLLECTING COMPREHENSIVE DATA FOR POOL: {pool_address}")
        print(f"Network: {network_id} | Max records per type: {max_records:,}")
        print(f"{'='*70}\n")
        
        data = {
            'pool_address': pool_address,
            'network_id': network_id,
            'swaps': [],
            'mints': [],
            'burns': [],
            'pool_metadata': None,
            'collection_timestamp': datetime.now().isoformat()
        }
        
        # Collect swaps
        print("📊 STEP 1/3: Collecting SWAPS...")
        data['swaps'] = self._collect_swaps_graph(pool_address, max_records)
        
        # Collect mints
        print("\n📊 STEP 2/3: Collecting MINTS...")
        data['mints'] = self._collect_mints_graph(pool_address, max_records)
        
        # Collect burns
        print("\n📊 STEP 3/3: Collecting BURNS...")
        data['burns'] = self._collect_burns_graph(pool_address, max_records)
        
        # Get pool metadata
        data['pool_metadata'] = self._get_pool_metadata_graph(pool_address)
        
        print(f"\n{'='*70}")
        print(f"✅ COLLECTION COMPLETE")
        print(f"Swaps: {len(data['swaps']):,} | Mints: {len(data['mints']):,} | Burns: {len(data['burns']):,}")
        print(f"{'='*70}\n")
        
        return data
    
    def _collect_swaps_graph(self, pool_address: str, max_records: int) -> List[Dict]:
        """Collect swap events using The Graph"""
        query = """
        query GetSwaps($pool: String!, $lastId: String!, $first: Int!) {
          swaps(
            first: $first
            where: { pool: $pool, id_gt: $lastId }
            orderBy: id
            orderDirection: asc
          ) {
            id
            timestamp
            transaction { id blockNumber gasPrice }
            token0 { id symbol decimals }
            token1 { id symbol decimals }
            sender
            recipient
            amount0
            amount1
            amountUSD
            sqrtPriceX96
            tick
            logIndex
          }
        }
        """
        return self._paginate_graph_query(query, 'swaps', {'pool': pool_address.lower()}, max_records)
    
    def _collect_mints_graph(self, pool_address: str, max_records: int) -> List[Dict]:
        """Collect mint events (liquidity additions)"""
        query = """
        query GetMints($pool: String!, $lastId: String!, $first: Int!) {
          mints(
            first: $first
            where: { pool: $pool, id_gt: $lastId }
            orderBy: id
            orderDirection: asc
          ) {
            id
            timestamp
            transaction { id blockNumber }
            token0 { id symbol decimals }
            token1 { id symbol decimals }
            owner
            sender
            origin
            amount0
            amount1
            amountUSD
            tickLower
            tickUpper
            logIndex
          }
        }
        """
        return self._paginate_graph_query(query, 'mints', {'pool': pool_address.lower()}, max_records)
    
    def _collect_burns_graph(self, pool_address: str, max_records: int) -> List[Dict]:
        """Collect burn events (liquidity removals)"""
        query = """
        query GetBurns($pool: String!, $lastId: String!, $first: Int!) {
          burns(
            first: $first
            where: { pool: $pool, id_gt: $lastId }
            orderBy: id
            orderDirection: asc
          ) {
            id
            timestamp
            transaction { id blockNumber }
            token0 { id symbol decimals }
            token1 { id symbol decimals }
            owner
            origin
            amount0
            amount1
            amountUSD
            tickLower
            tickUpper
            logIndex
          }
        }
        """
        return self._paginate_graph_query(query, 'burns', {'pool': pool_address.lower()}, max_records)
    
    def _get_pool_metadata_graph(self, pool_address: str) -> Dict:
        """Get pool metadata"""
        query = """
        query GetPool($id: String!) {
          pool(id: $id) {
            id
            token0 { id symbol name decimals }
            token1 { id symbol name decimals }
            feeTier
            liquidity
            sqrtPrice
            tick
            token0Price
            token1Price
            volumeUSD
            txCount
            totalValueLockedUSD
            createdAtTimestamp
          }
        }
        """
        
        try:
            response = self.session.post(
                self.graph_url,
                json={'query': query, 'variables': {'id': pool_address.lower()}},
                timeout=30
            )
            response.raise_for_status()
            result = response.json()
            return result.get('data', {}).get('pool')
        except Exception as e:
            print(f"Warning: Could not fetch pool metadata: {e}")
            return None
    
    def _paginate_graph_query(self, query: str, data_key: str, extra_vars: Dict, max_records: int) -> List[Dict]:
        """Generic pagination for The Graph queries"""
        all_data = []
        last_id = ""
        total_fetched = 0
        batch_size = 1000
        
        start_time = time.time()
        
        while total_fetched < max_records:
            variables = {
                'lastId': last_id,
                'first': min(batch_size, max_records - total_fetched),
                **extra_vars
            }
            
            try:
                response = self.session.post(
                    self.graph_url,
                    json={'query': query, 'variables': variables},
                    timeout=30
                )
                response.raise_for_status()
                result = response.json()
                
                if 'errors' in result:
                    raise Exception(f"GraphQL Error: {result['errors']}")
                
                records = result.get('data', {}).get(data_key, [])
                
                if not records:
                    break
                
                all_data.extend(records)
                total_fetched += len(records)
                last_id = records[-1]['id']
                
                elapsed = time.time() - start_time
                rate = total_fetched / elapsed if elapsed > 0 else 0
                eta = (max_records - total_fetched) / rate if rate > 0 else 0
                
                print(f"  Fetched: {total_fetched:,}/{max_records:,} ({total_fetched/max_records*100:.1f}%) | "
                      f"Rate: {rate:.0f}/s | ETA: {eta:.0f}s")
                
                time.sleep(1)  # Rate limiting
                
            except Exception as e:
                print(f"  Error: {str(e)}")
                break
        
        print(f"  ✓ Collected {total_fetched:,} {data_key}")
        return all_data
    
    def preprocess_for_rl(self, raw_data: Dict, time_window: int = 300) -> Dict:
        """
        Pre-process and align data for RL training
        
        Args:
            raw_data: Raw data from collect_comprehensive_pool_data
            time_window: Time window in seconds for aggregation (default: 5 min)
        
        Returns:
            Processed data with time-aligned features
        """
        print(f"\n{'='*70}")
        print(f"PRE-PROCESSING DATA FOR RL TRAINING")
        print(f"Time window: {time_window}s ({time_window/60:.1f} minutes)")
        print(f"{'='*70}\n")
        
        # Convert to DataFrames
        df_swaps = pd.DataFrame(raw_data['swaps'])
        df_mints = pd.DataFrame(raw_data['mints'])
        df_burns = pd.DataFrame(raw_data['burns'])
        
        print(f"Raw data loaded:")
        print(f"  Swaps: {len(df_swaps):,} | Mints: {len(df_mints):,} | Burns: {len(df_burns):,}")
        
        # Extract timestamps and convert to datetime
        if not df_swaps.empty:
            df_swaps['timestamp'] = pd.to_numeric(df_swaps['timestamp'])
            df_swaps['datetime'] = pd.to_datetime(df_swaps['timestamp'], unit='s')
            df_swaps['block'] = df_swaps['transaction'].apply(lambda x: int(x['blockNumber']))
        
        if not df_mints.empty:
            df_mints['timestamp'] = pd.to_numeric(df_mints['timestamp'])
            df_mints['datetime'] = pd.to_datetime(df_mints['timestamp'], unit='s')
            df_mints['block'] = df_mints['transaction'].apply(lambda x: int(x['blockNumber']))
        
        if not df_burns.empty:
            df_burns['timestamp'] = pd.to_numeric(df_burns['timestamp'])
            df_burns['datetime'] = pd.to_datetime(df_burns['timestamp'], unit='s')
            df_burns['block'] = df_burns['transaction'].apply(lambda x: int(x['blockNumber']))
        
        # Create unified timeline
        all_timestamps = []
        if not df_swaps.empty:
            all_timestamps.extend(df_swaps['timestamp'].tolist())
        if not df_mints.empty:
            all_timestamps.extend(df_mints['timestamp'].tolist())
        if not df_burns.empty:
            all_timestamps.extend(df_burns['timestamp'].tolist())
        
        if not all_timestamps:
            print("⚠️  No data to process")
            return None
        
        min_time = min(all_timestamps)
        max_time = max(all_timestamps)
        
        print(f"\nTime range:")
        print(f"  Start: {datetime.fromtimestamp(min_time)}")
        print(f"  End:   {datetime.fromtimestamp(max_time)}")
        print(f"  Duration: {(max_time - min_time) / 86400:.1f} days")
        
        # Create time windows
        time_bins = np.arange(min_time, max_time + time_window, time_window)
        num_windows = len(time_bins) - 1
        print(f"\nCreated {num_windows:,} time windows of {time_window}s each")
        
        # Aggregate data by time window
        rl_data = self._aggregate_by_time_window(
            df_swaps, df_mints, df_burns, time_bins, time_window
        )
        
        # Calculate cumulative features and state variables
        rl_data = self._calculate_rl_features(rl_data)
        
        print(f"\n✅ Pre-processing complete!")
        print(f"Generated {len(rl_data):,} sequential time steps for RL training")
        
        result = {
            'rl_data': rl_data,
            'metadata': {
                'pool_address': raw_data['pool_address'],
                'time_window': time_window,
                'start_time': min_time,
                'end_time': max_time,
                'num_windows': len(rl_data),
                'feature_names': list(rl_data.columns) if isinstance(rl_data, pd.DataFrame) else [],
                'pool_metadata': raw_data['pool_metadata']
            }
        }
        
        return result
    
    def _aggregate_by_time_window(self, df_swaps: pd.DataFrame, df_mints: pd.DataFrame,
                                   df_burns: pd.DataFrame, time_bins: np.ndarray,
                                   time_window: int) -> pd.DataFrame:
        """Aggregate all events by time window"""
        
        print("\nAggregating data by time window...")
        
        windows = []
        
        for i in range(len(time_bins) - 1):
            window_start = time_bins[i]
            window_end = time_bins[i + 1]
            
            window_data = {
                'window_start': window_start,
                'window_end': window_end,
                'window_midpoint': (window_start + window_end) / 2,
                'datetime': datetime.fromtimestamp(window_start),
            }
            
            # Swap aggregations
            if not df_swaps.empty:
                swaps_in_window = df_swaps[
                    (df_swaps['timestamp'] >= window_start) & 
                    (df_swaps['timestamp'] < window_end)
                ]
                
                window_data['num_swaps'] = len(swaps_in_window)
                window_data['swap_volume_usd'] = swaps_in_window['amountUSD'].astype(float).sum() if len(swaps_in_window) > 0 else 0
                window_data['swap_volume_token0'] = swaps_in_window['amount0'].astype(float).abs().sum() if len(swaps_in_window) > 0 else 0
                window_data['swap_volume_token1'] = swaps_in_window['amount1'].astype(float).abs().sum() if len(swaps_in_window) > 0 else 0
                
                # Price tracking
                if len(swaps_in_window) > 0:
                    window_data['final_sqrt_price'] = float(swaps_in_window.iloc[-1]['sqrtPriceX96'])
                    window_data['final_tick'] = int(swaps_in_window.iloc[-1]['tick'])
                    window_data['avg_sqrt_price'] = swaps_in_window['sqrtPriceX96'].astype(float).mean()
                    window_data['price_volatility'] = swaps_in_window['sqrtPriceX96'].astype(float).std()
                else:
                    window_data['final_sqrt_price'] = None
                    window_data['final_tick'] = None
                    window_data['avg_sqrt_price'] = None
                    window_data['price_volatility'] = 0
            else:
                window_data.update({
                    'num_swaps': 0, 'swap_volume_usd': 0, 'swap_volume_token0': 0,
                    'swap_volume_token1': 0, 'final_sqrt_price': None, 'final_tick': None,
                    'avg_sqrt_price': None, 'price_volatility': 0
                })
            
            # Mint aggregations (liquidity additions)
            if not df_mints.empty:
                mints_in_window = df_mints[
                    (df_mints['timestamp'] >= window_start) & 
                    (df_mints['timestamp'] < window_end)
                ]
                
                window_data['num_mints'] = len(mints_in_window)
                window_data['mint_amount_usd'] = mints_in_window['amountUSD'].astype(float).sum() if len(mints_in_window) > 0 else 0
                window_data['mint_amount_token0'] = mints_in_window['amount0'].astype(float).sum() if len(mints_in_window) > 0 else 0
                window_data['mint_amount_token1'] = mints_in_window['amount1'].astype(float).sum() if len(mints_in_window) > 0 else 0
            else:
                window_data.update({
                    'num_mints': 0, 'mint_amount_usd': 0,
                    'mint_amount_token0': 0, 'mint_amount_token1': 0
                })
            
            # Burn aggregations (liquidity removals)
            if not df_burns.empty:
                burns_in_window = df_burns[
                    (df_burns['timestamp'] >= window_start) & 
                    (df_burns['timestamp'] < window_end)
                ]
                
                window_data['num_burns'] = len(burns_in_window)
                window_data['burn_amount_usd'] = burns_in_window['amountUSD'].astype(float).sum() if len(burns_in_window) > 0 else 0
                window_data['burn_amount_token0'] = burns_in_window['amount0'].astype(float).sum() if len(burns_in_window) > 0 else 0
                window_data['burn_amount_token1'] = burns_in_window['amount1'].astype(float).sum() if len(burns_in_window) > 0 else 0
            else:
                window_data.update({
                    'num_burns': 0, 'burn_amount_usd': 0,
                    'burn_amount_token0': 0, 'burn_amount_token1': 0
                })
            
            # Net liquidity change
            window_data['net_liquidity_change_usd'] = window_data['mint_amount_usd'] - window_data['burn_amount_usd']
            
            windows.append(window_data)
        
        df_windows = pd.DataFrame(windows)
        print(f"  ✓ Created {len(df_windows):,} time-aligned windows")
        
        return df_windows
    
    def _calculate_rl_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate RL-specific features from aggregated data"""
        
        print("\nCalculating RL features...")
        
        # Forward fill prices to handle gaps
        df['final_sqrt_price'] = df['final_sqrt_price'].fillna(method='ffill')
        df['final_tick'] = df['final_tick'].fillna(method='ffill')
        
        # Calculate returns (price changes)
        df['price_return'] = df['final_sqrt_price'].pct_change()
        df['log_return'] = np.log(df['final_sqrt_price'] / df['final_sqrt_price'].shift(1))
        
        # Cumulative volumes
        df['cumulative_swap_volume'] = df['swap_volume_usd'].cumsum()
        df['cumulative_mint_volume'] = df['mint_amount_usd'].cumsum()
        df['cumulative_burn_volume'] = df['burn_amount_usd'].cumsum()
        
        # Rolling statistics (lookback windows for RL state)
        for window in [5, 10, 20]:
            df[f'swap_volume_ma_{window}'] = df['swap_volume_usd'].rolling(window).mean()
            df[f'price_volatility_ma_{window}'] = df['price_volatility'].rolling(window).mean()
            df[f'num_swaps_ma_{window}'] = df['num_swaps'].rolling(window).mean()
        
        # Liquidity metrics
        df['net_liquidity_flow'] = (df['mint_amount_usd'] - df['burn_amount_usd']).cumsum()
        
        # Activity metrics
        df['total_activity'] = df['num_swaps'] + df['num_mints'] + df['num_burns']
        
        # Fill NaN values
        df = df.fillna(0)
        
        print(f"  ✓ Added {len(df.columns):,} features")
        print(f"\nFeature categories:")
        print(f"  - Price features: price_return, log_return, volatility")
        print(f"  - Volume features: swap/mint/burn volumes (instant + cumulative)")
        print(f"  - Activity features: counts of swaps/mints/burns")
        print(f"  - Rolling features: MA_5, MA_10, MA_20 for volumes and volatility")
        print(f"  - Liquidity features: net liquidity flow")
        
        return df
    
    def save_rl_dataset(self, processed_data: Dict, output_dir: str = "rl_dataset"):
        """Save processed RL dataset with proper structure"""
        
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)
        
        pool_name = processed_data['metadata']['pool_address'][:10]
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Save main RL training data
        rl_df = processed_data['rl_data']
        
        # CSV format
        csv_path = output_path / f"{pool_name}_rl_data_{timestamp}.csv"
        rl_df.to_csv(csv_path, index=False)
        print(f"\n✓ Saved RL data (CSV): {csv_path}")
        
        # Parquet format (better for large datasets)
        parquet_path = output_path / f"{pool_name}_rl_data_{timestamp}.parquet"
        rl_df.to_parquet(parquet_path, index=False)
        print(f"✓ Saved RL data (Parquet): {parquet_path}")
        
        # Save metadata
        metadata_path = output_path / f"{pool_name}_metadata_{timestamp}.json"
        with open(metadata_path, 'w') as f:
            json.dump(processed_data['metadata'], f, indent=2, default=str)
        print(f"✓ Saved metadata: {metadata_path}")
        
        # Save feature statistics for normalization
        stats = {
            'feature_stats': {
                col: {
                    'mean': float(rl_df[col].mean()),
                    'std': float(rl_df[col].std()),
                    'min': float(rl_df[col].min()),
                    'max': float(rl_df[col].max())
                }
                for col in rl_df.select_dtypes(include=[np.number]).columns
            }
        }
        
        stats_path = output_path / f"{pool_name}_stats_{timestamp}.json"
        with open(stats_path, 'w') as f:
            json.dump(stats, f, indent=2)
        print(f"✓ Saved feature statistics: {stats_path}")
        
        print(f"\n{'='*70}")
        print(f"✅ DATASET SAVED SUCCESSFULLY")
        print(f"Location: {output_path.absolute()}")
        print(f"{'='*70}\n")


def main():
    parser = argparse.ArgumentParser(
        description='Uniswap V3 RL Training Data Pipeline',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
            Example Usage:
            # Collect and process data for USDC/ETH pool
            python script.py --pool 0x8ad599c3A0ff1De082011EFDDc58f1908eb6e6D8 \\
                            --records 500000 --time-window 300
            
            # Use 1-minute windows for high-frequency RL
            python script.py --pool 0x8ad599c3A0ff1De082011EFDDc58f1908eb6e6D8 \\
                            --time-window 60 --records 100000
            
            # Collect 1M records with 15-minute aggregation
            python script.py --pool 0x88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640 \\
                            --records 1000000 --time-window 900
                    """
    )
    
    parser.add_argument('--pool', type=str, required=True,
                       help='Pool address to collect data from')
    parser.add_argument('--network', type=int, default=1,
                       help='Network ID (1=Ethereum, default: 1)')
    parser.add_argument('--records', type=int, default=500000,
                       help='Max records per data type (default: 500000)')
    parser.add_argument('--time-window', type=int, default=300,
                       help='Time window in seconds for aggregation (default: 300s = 5min)')
    parser.add_argument('--output-dir', type=str, default='rl_dataset',
                       help='Output directory for processed data')
    parser.add_argument('--api-key', type=str,
                       help='Defined.fi API key (optional)')
    
    args = parser.parse_args()
    
    print("\n" + "="*70)
    print("🤖 UNISWAP V3 RL TRAINING DATA PIPELINE")
    print("="*70)
    
    # Initialize pipeline
    pipeline = UniswapDataExtractor(api_key=args.api_key)
    
    # Step 1: Collect comprehensive data
    raw_data = pipeline.collect_comprehensive_pool_data(
        pool_address=args.pool,
        network_id=args.network,
        max_records=args.records
    )
    
    # Step 2: Pre-process for RL
    processed_data = pipeline.preprocess_for_rl(
        raw_data=raw_data,
        time_window=args.time_window
    )
    
    if processed_data is None:
        print("❌ No data to process. Exiting.")
        return 1
    
    # Step 3: Save dataset
    pipeline.save_rl_dataset(
        processed_data=processed_data,
        output_dir=args.output_dir
    )
    
    print("\n✅ PIPELINE COMPLETE! Ready for RL training.\n")
    
    return 0


if __name__ == "__main__":
    exit(main())