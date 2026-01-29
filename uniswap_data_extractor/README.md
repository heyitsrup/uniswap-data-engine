# Uniswap V3 Data Extractor (Modular Version)

Clean, modular Python package for extracting historical Uniswap V3 data via Defined.fi API.

## 📁 Project Structure

```
uniswap_extractor/
├── __init__.py          # Package initialization
├── api_client.py        # Low-level HTTP/GraphQL client
├── queries.py           # GraphQL query definitions
├── fetchers.py          # High-level data fetching functions
├── writers.py           # CSV writing utilities
└── extractors.py        # Bulk extraction with pagination

main.py                  # Example usage script
requirements.txt         # Dependencies
```

## 🎯 Module Responsibilities

### `api_client.py`
- HTTP client for Defined.fi GraphQL endpoint
- Handles authentication and request execution
- Returns raw JSON responses

### `queries.py`
- All GraphQL query definitions
- Configurable for raw vs enriched data
- Swaps, liquidity events, and pool stats queries

### `fetchers.py`
- High-level data fetching interface
- Uses queries and client to fetch data
- Single-page fetches with cursor support

### `writers.py`
- CSV file writing with context managers
- Separate writers for swaps and liquidity events
- Configurable columns (raw vs enriched)

### `extractors.py`
- Bulk extraction with pagination
- Progress tracking and rate limiting
- Coordinates fetchers and writers

## 🚀 Quick Start

### 1. Install Dependencies
```bash
pip install requests
```

### 2. Set API Key
```bash
export DEFINED_FI_API_KEY='your-api-key-here'
```

### 3. Run Example
```bash
python -m uniswap_data_extractor.script
```

## 📖 Usage Examples

### Basic Usage (Enriched Data)
```python
from uniswap_extractor import DefinedFiClient, UniswapDataFetcher, BulkExtractor

# Initialize
client = DefinedFiClient(api_key="your-key")
fetcher = UniswapDataFetcher(client, include_enriched=True)
extractor = BulkExtractor(fetcher)

# Extract data
extractor.extract_swaps(
    pool_address="0x88e6a0c2ddd26feeb64f039a2c41296fcb3f5640",
    target_records=500000,
    output_file="swaps.csv"
)
```

### RAW Data Only (No USD, No Prices)
```python
# Initialize with raw data mode
fetcher = UniswapDataFetcher(client, include_enriched=False)
extractor = BulkExtractor(fetcher)

# Extract raw blockchain data only
extractor.extract_swaps(
    pool_address="0x88e6a0c2ddd26feeb64f039a2c41296fcb3f5640",
    target_records=500000,
    output_file="swaps_raw.csv"
)
```

### Single Page Fetch
```python
# Fetch single page of swaps
result = fetcher.fetch_swaps(
    pool_address="0x88e6a0c2ddd26feeb64f039a2c41296fcb3f5640",
    limit=100
)

swaps = result['data']['swaps']['items']
next_cursor = result['data']['swaps']['cursor']
```

### Custom CSV Writing
```python
from uniswap_extractor.writers import SwapCSVWriter

with SwapCSVWriter('my_swaps.csv', include_enriched=False) as writer:
    # Fetch and write data in batches
    for batch in fetch_data_batches():
        writer.write_batch(batch)
```

### Pool Statistics
```python
pool_stats = fetcher.fetch_pool_stats(
    pool_address="0x88e6a0c2ddd26feeb64f039a2c41296fcb3f5640",
    network_id=1
)

pool_data = pool_stats['data']['getPoolByAddress']
print(f"Reserve: ${pool_data['reserveUsd']}")
print(f"24h Volume: ${pool_data['volumeUsd24h']}")
```

## 🔧 Configuration Options

### Include Enriched Data
```python
# With USD values and calculated prices
fetcher = UniswapDataFetcher(client, include_enriched=True)

# Raw blockchain data only
fetcher = UniswapDataFetcher(client, include_enriched=False)
```

### Rate Limiting
```python
# Adjust delay between API requests (default: 0.5s)
extractor = BulkExtractor(fetcher, rate_limit_delay=1.0)
```

### Network Selection
```python
# Ethereum mainnet (default)
pool_stats = fetcher.fetch_pool_stats(pool_address, network_id=1)

# Polygon
pool_stats = fetcher.fetch_pool_stats(pool_address, network_id=137)

# Arbitrum
pool_stats = fetcher.fetch_pool_stats(pool_address, network_id=42161)
```

## 📊 Data Outputs

### Enriched Mode (include_enriched=True)
**Swaps CSV columns:**
- timestamp, block_number, transaction_hash
- token0_address, token0_symbol, token1_address, token1_symbol
- amount0, amount1
- sender, recipient
- **amount_usd, price_usd, price0, price1** ← Enriched fields

**Liquidity Events CSV columns:**
- timestamp, block_number, transaction_hash, event_type
- token0_address, token0_symbol, token1_address, token1_symbol
- amount0, amount1
- sender, owner, liquidity, tick_lower, tick_upper
- **amount_usd** ← Enriched field

### Raw Mode (include_enriched=False)
**Swaps CSV columns:**
- timestamp, block_number, transaction_hash
- token0_address, token0_symbol, token1_address, token1_symbol
- amount0, amount1
- sender, recipient
- ❌ No USD values, no calculated prices

**Liquidity Events CSV columns:**
- timestamp, block_number, transaction_hash, event_type
- token0_address, token0_symbol, token1_address, token1_symbol
- amount0, amount1
- sender, owner, liquidity, tick_lower, tick_upper
- ❌ No USD values

## 🧪 Testing Individual Modules

### Test API Client
```python
from uniswap_extractor.api_client import DefinedFiClient

client = DefinedFiClient(api_key="your-key")
response = client.execute_query("{ __typename }")
print(response)
```

### Test Queries
```python
from uniswap_extractor.queries import UniswapQueries

queries = UniswapQueries()
query = queries.get_swaps_query(include_enriched=False)
print(query)
```

### Test Writers
```python
from uniswap_extractor.writers import SwapCSVWriter

test_data = [{
    'timestamp': 1234567890,
    'blockNumber': 12345,
    'transactionHash': '0xabc...',
    'token0': {'address': '0x...', 'symbol': 'USDC'},
    'token1': {'address': '0x...', 'symbol': 'ETH'},
    'amount0': '1000',
    'amount1': '0.5',
    'sender': '0x...',
    'recipient': '0x...'
}]

with SwapCSVWriter('test.csv', include_enriched=False) as writer:
    writer.write_batch(test_data)
```

## 🎨 Customization

### Add Custom Query
Edit `queries.py`:
```python
@staticmethod
def get_custom_query() -> str:
    return """
    query CustomQuery($param: String!) {
      customEndpoint(param: $param) {
        field1
        field2
      }
    }
    """
```

### Create Custom Writer
```python
from uniswap_extractor.writers import SwapCSVWriter

class CustomCSVWriter(SwapCSVWriter):
    def write_batch(self, swaps):
        # Custom processing
        processed = self.process_data(swaps)
        super().write_batch(processed)
```

### Add New Extractor
```python
from uniswap_extractor.extractors import BulkExtractor

class CustomExtractor(BulkExtractor):
    def extract_custom_data(self, params):
        # Custom extraction logic
        pass
```

## 🔍 Comparison: Enriched vs Raw

| Field | Enriched | Raw |
|-------|----------|-----|
| timestamp | ✅ | ✅ |
| block_number | ✅ | ✅ |
| transaction_hash | ✅ | ✅ |
| token addresses | ✅ | ✅ |
| token amounts | ✅ | ✅ |
| **amount_usd** | ✅ | ❌ |
| **price_usd** | ✅ | ❌ |
| **price0** | ✅ | ❌ |
| **price1** | ✅ | ❌ |

**Use Enriched when:** You need USD values for analysis, trading, or reporting.

**Use Raw when:** You want pure blockchain data for custom calculations or to avoid any API preprocessing.

## 📈 Performance

- **100 records/request** (API limit)
- **~0.5s delay** between requests (configurable)
- **~50 minutes** for 500,000 records (default settings)
- **Streaming writes** - no memory issues with large datasets

## 🐛 Troubleshooting

### Import Errors
```bash
# Ensure you're in the parent directory
cd /path/to/project
python main.py
```

### API Rate Limits
```python
# Increase delay if hitting rate limits
extractor = BulkExtractor(fetcher, rate_limit_delay=1.0)
```

### Memory Issues
The modular design uses streaming writes, so memory usage is minimal regardless of dataset size.

## 🎯 Why Modular?

✅ **Testable** - Each module can be tested independently  
✅ **Reusable** - Import only what you need  
✅ **Maintainable** - Changes isolated to specific modules  
✅ **Extensible** - Easy to add new functionality  
✅ **Readable** - Clear separation of concerns  

## 📝 License

MIT License - Free to use and modify