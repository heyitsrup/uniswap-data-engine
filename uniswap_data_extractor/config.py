"""
Configuration for blockchain networks and DEX protocols
Explicit specification of which chain and which DEX to query
"""

from enum import Enum
from typing import Dict, NamedTuple


class Network(Enum):
    """Supported blockchain networks"""
    ETHEREUM = 1
    POLYGON = 137
    ARBITRUM = 42161
    OPTIMISM = 10
    BASE = 8453
    BSC = 56
    AVALANCHE = 43114


class DEXProtocol(Enum):
    """Supported DEX protocols"""
    UNISWAP_V2 = "uniswap_v2"
    UNISWAP_V3 = "uniswap_v3"
    SUSHISWAP = "sushiswap"
    PANCAKESWAP = "pancakeswap"
    CURVE = "curve"
    BALANCER = "balancer"
    TRADER_JOE = "trader_joe"


class PoolConfig(NamedTuple):
    """Configuration for a specific pool"""
    pool_address: str
    network: Network
    dex_protocol: DEXProtocol
    description: str = ""


# Common Uniswap V3 pools on Ethereum
COMMON_POOLS = {
    "USDC_ETH_005": PoolConfig(
        pool_address="0x88e6a0c2ddd26feeb64f039a2c41296fcb3f5640",
        network=Network.ETHEREUM,
        dex_protocol=DEXProtocol.UNISWAP_V3,
        description="USDC/ETH 0.05% fee tier"
    ),
    "USDC_ETH_030": PoolConfig(
        pool_address="0x8ad599c3a0ff1de082011efddc58f1908eb6e6d8",
        network=Network.ETHEREUM,
        dex_protocol=DEXProtocol.UNISWAP_V3,
        description="USDC/ETH 0.3% fee tier"
    ),
    "WBTC_ETH_030": PoolConfig(
        pool_address="0xcbcdf9626bc03e24f779434178a73a0b4bad62ed",
        network=Network.ETHEREUM,
        dex_protocol=DEXProtocol.UNISWAP_V3,
        description="WBTC/ETH 0.3% fee tier"
    ),
    "DAI_USDC_001": PoolConfig(
        pool_address="0x5777d92f208679db4b9778590fa3cab3ac9e2168",
        network=Network.ETHEREUM,
        dex_protocol=DEXProtocol.UNISWAP_V3,
        description="DAI/USDC 0.01% fee tier"
    ),
}


def validate_pool_config(pool_config: PoolConfig) -> bool:
    """
    Validate that pool configuration is complete and consistent
    
    Args:
        pool_config: Pool configuration to validate
        
    Returns:
        True if valid, raises ValueError otherwise
    """
    if not pool_config.pool_address:
        raise ValueError("Pool address cannot be empty")
    
    if not pool_config.pool_address.startswith("0x"):
        raise ValueError(f"Invalid pool address format: {pool_config.pool_address}")
    
    if len(pool_config.pool_address) != 42:
        raise ValueError(f"Pool address must be 42 characters: {pool_config.pool_address}")
    
    if not isinstance(pool_config.network, Network):
        raise ValueError(f"Invalid network: {pool_config.network}")
    
    if not isinstance(pool_config.dex_protocol, DEXProtocol):
        raise ValueError(f"Invalid DEX protocol: {pool_config.dex_protocol}")
    
    return True


def get_network_name(network: Network) -> str:
    """Get human-readable network name"""
    names = {
        Network.ETHEREUM: "Ethereum Mainnet",
        Network.POLYGON: "Polygon",
        Network.ARBITRUM: "Arbitrum One",
        Network.OPTIMISM: "Optimism",
        Network.BASE: "Base",
        Network.BSC: "BNB Smart Chain",
        Network.AVALANCHE: "Avalanche C-Chain"
    }
    return names.get(network, network.name)


def get_dex_name(dex: DEXProtocol) -> str:
    """Get human-readable DEX name"""
    names = {
        DEXProtocol.UNISWAP_V2: "Uniswap V2",
        DEXProtocol.UNISWAP_V3: "Uniswap V3",
        DEXProtocol.SUSHISWAP: "SushiSwap",
        DEXProtocol.PANCAKESWAP: "PancakeSwap",
        DEXProtocol.CURVE: "Curve Finance",
        DEXProtocol.BALANCER: "Balancer",
        DEXProtocol.TRADER_JOE: "Trader Joe"
    }
    return names.get(dex, dex.value)