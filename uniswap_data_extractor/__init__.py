"""
DEX Data Extractor (Uniswap V3, SushiSwap, etc.)
Modular package for extracting historical trade and liquidity data
"""

from .api_client import DefinedFiClient
from .queries import UniswapQueries
from .fetch_functions import DEXDataFetcher
from .write_functions import SwapCSVWriter, LiquidityEventCSVWriter
from .extract_functions import BulkExtractor
from .config import (
    Network,
    DEXProtocol,
    PoolConfig,
    COMMON_POOLS,
    validate_pool_config,
    get_network_name,
    get_dex_name
)

__version__ = "2.0.0"
__all__ = [
    'DefinedFiClient',
    'UniswapQueries',
    'DEXDataFetcher',
    'SwapCSVWriter',
    'LiquidityEventCSVWriter',
    'BulkExtractor',
    'Network',
    'DEXProtocol',
    'PoolConfig',
    'COMMON_POOLS',
    'validate_pool_config',
    'get_network_name',
    'get_dex_name'
]