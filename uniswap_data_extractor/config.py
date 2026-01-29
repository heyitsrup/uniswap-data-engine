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
    # https://app.uniswap.org/explore/pools/ethereum/0x06cd6245156c3608AE67D690c125E86A8bc6a88C
    "OMIKAMI_USDC_030": PoolConfig(
        pool_address="0x06cd6245156c3608AE67D690c125E86A8bc6a88C",
        network=Network.ETHEREUM,
        dex_protocol=DEXProtocol.UNISWAP_V3,
        description="OMIKAMI/USDC 0.3% fee tier"
    ),
    # https://app.uniswap.org/explore/pools/ethereum/0x21b8065d10f73EE2e260e5B47D3344d3Ced7596E
    "WISE_ETH_030": PoolConfig(
        pool_address="0x21b8065d10f73EE2e260e5B47D3344d3Ced7596E",
        network=Network.ETHEREUM,
        dex_protocol=DEXProtocol.UNISWAP_V3,
        description="WISE/ETH 0.3% fee tier"
    ),
    # https://app.uniswap.org/explore/pools/ethereum/0x4e68Ccd3E89f51C3074ca5072bbAC773960dFa36
    "ETH_USDT_030": PoolConfig(
        pool_address="0x4e68Ccd3E89f51C3074ca5072bbAC773960dFa36",
        network=Network.ETHEREUM,
        dex_protocol=DEXProtocol.UNISWAP_V3,
        description="ETH/USDT 0.3% fee tier"
    ),
    # https://app.uniswap.org/explore/pools/ethereum/0xCBCdF9626bC03E24f779434178A73a0B4bad62eD
    "WBTC_ETH_030": PoolConfig(
        pool_address="0xCBCdF9626bC03E24f779434178A73a0B4bad62eD",
        network=Network.ETHEREUM,
        dex_protocol=DEXProtocol.UNISWAP_V3,
        description="WBTC/ETH 0.3% fee tier"
    ),
    # https://app.uniswap.org/explore/pools/ethereum/0x88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640
    "USDC_ETH_005": PoolConfig(
        pool_address="0x88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640",
        network=Network.ETHEREUM,
        dex_protocol=DEXProtocol.UNISWAP_V3,
        description="USDC/ETH 0.05% fee tier"
    ),
    # https://app.uniswap.org/explore/pools/ethereum/0x99ac8cA7087fA4A2A1FB6357269965A2014ABc35
    "WBTC_USDC_030": PoolConfig(
        pool_address="0x99ac8cA7087fA4A2A1FB6357269965A2014ABc35",
        network=Network.ETHEREUM,
        dex_protocol=DEXProtocol.UNISWAP_V3,
        description="WBTC/USDC 0.3% fee tier"
    ),
    # https://app.uniswap.org/explore/pools/ethereum/0xC5c134A1f112efA96003f8559Dba6fAC0BA77692
    "WHITE_ETH_001": PoolConfig(
        pool_address="0xC5c134A1f112efA96003f8559Dba6fAC0BA77692",
        network=Network.ETHEREUM,
        dex_protocol=DEXProtocol.UNISWAP_V3,
        description="LINK/ETH 0.01% fee tier"
    ),
    # https://app.uniswap.org/explore/pools/ethereum/0x9Db9e0e53058C89e5B94e29621a205198648425B
    "WBTC_USDT_030": PoolConfig(
        pool_address="0x9Db9e0e53058C89e5B94e29621a205198648425B",
        network=Network.ETHEREUM,
        dex_protocol=DEXProtocol.UNISWAP_V3,
        description="WBTC/USDT 0.3% fee tier"
    ),
    # https://app.uniswap.org/explore/pools/ethereum/0x8ad599c3A0ff1De082011EFDDc58f1908eb6e6D8
    "USDC_ETH_030": PoolConfig(
        pool_address="0x8ad599c3A0ff1De082011EFDDc58f1908eb6e6D8",
        network=Network.ETHEREUM,
        dex_protocol=DEXProtocol.UNISWAP_V3,
        description="USDC/ETH 0.3% fee tier"
    ),
    # https://app.uniswap.org/explore/pools/ethereum/0xdce6394339af00981949f5f3baf27e3610c76326a700af57e4b3e3ae4977f78d
    "ETH_USDC_030": PoolConfig(
        pool_address="0xdce6394339af00981949f5f3baf27e3610c76326a700af57e4b3e3ae4977f78d",
        network=Network.ETHEREUM,
        dex_protocol=DEXProtocol.UNISWAP_V3,
        description="ETH/USDC 0.3% fee tier"
    ),
    # https://app.uniswap.org/explore/pools/ethereum/0xa6Cc3C2531FdaA6Ae1A3CA84c2855806728693e8
    "LINK_ETH_030": PoolConfig(
        pool_address="0xa6Cc3C2531FdaA6Ae1A3CA84c2855806728693e8",
        network=Network.ETHEREUM,
        dex_protocol=DEXProtocol.UNISWAP_V3,
        description="LINK/ETH 0.3% fee tier"
    ),
    # https://app.uniswap.org/explore/pools/ethereum/0xe8f7c89C5eFa061e340f2d2F206EC78FD8f7e124
    "WBTC_cbBTC_001": PoolConfig(
        pool_address="0xe8f7c89C5eFa061e340f2d2F206EC78FD8f7e124",
        network=Network.ETHEREUM,
        dex_protocol=DEXProtocol.UNISWAP_V3,
        description="WBTC/cbBTC 0.01% fee tier"
    ),
    # https://app.uniswap.org/explore/pools/ethereum/0xA43fe16908251ee70EF74718545e4FE6C5cCEc9f
    "PEPE_ETH_030": PoolConfig(
        pool_address="0xA43fe16908251ee70EF74718545e4FE6C5cCEc9f",
        network=Network.ETHEREUM,
        dex_protocol=DEXProtocol.UNISWAP_V3,
        description="PEPE/ETH 0.3% fee tier"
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