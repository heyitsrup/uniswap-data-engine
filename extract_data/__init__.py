"""
Codex DEX Data Extractor
Modular package for extracting historical trade and liquidity data using Codex API
"""

from .api_client import CodexClient
from .codex_queries import CodexQueries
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

__version__ = "3.0.0"
__all__ = [
    'CodexClient',
    'CodexQueries',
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