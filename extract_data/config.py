from typing import NamedTuple

class PoolConfig(NamedTuple):
    pool_address: str
    network: str = "Ethereum Mainnet"
    network_id: int = 1
    dex_protocol: str = "Uniswap V3"
    description: str = ""

# Common Uniswap V3 pools on Ethereum
COMMON_POOLS = {
    # https://app.uniswap.org/explore/pools/ethereum/0x21b8065d10f73EE2e260e5B47D3344d3Ced7596E
    "WISE_ETH_030": PoolConfig(
        pool_address="0x21b8065d10f73EE2e260e5B47D3344d3Ced7596E",
        description="WISE/ETH 0.3% fee tier"
    ),
    # https://app.uniswap.org/explore/pools/ethereum/0x88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640
    "USDC_ETH_005": PoolConfig(
        pool_address="0x88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640",
        description="USDC/ETH 0.05% fee tier"
    ),
    # https://app.uniswap.org/explore/pools/ethereum/0x4e68Ccd3E89f51C3074ca5072bbAC773960dFa36
    "ETH_USDT_030": PoolConfig(
        pool_address="0x4e68Ccd3E89f51C3074ca5072bbAC773960dFa36",
        description="ETH/USDT 0.3% fee tier"
    ),
    # https://app.uniswap.org/explore/pools/base/0x6c561B446416E1A00E8E93E221854d6eA4171372
    "ETH_USDC_005": PoolConfig(
        pool_address="0x6c561B446416E1A00E8E93E221854d6eA4171372",
        description="ETH/USDC 0.05% fee tier"
    ),
    # https://app.uniswap.org/explore/pools/ethereum/0xCBCdF9626bC03E24f779434178A73a0B4bad62eD
    "WBTC_ETH_005": PoolConfig(
        pool_address="0xCBCdF9626bC03E24f779434178A73a0B4bad62eD",
        description="WBTC/ETH 0.05% fee tier"
    ),
    # https://app.uniswap.org/explore/pools/ethereum/0x99ac8cA7087fA4A2A1FB6357269965A2014ABc35
    "WBTC_USDC_030": PoolConfig(
        pool_address="0x99ac8cA7087fA4A2A1FB6357269965A2014ABc35",
        description="WBTC/USDC 0.3% fee tier"
    )
}


def validate_pool_config(pool_config: PoolConfig) -> bool:
    if not pool_config.pool_address:
        raise ValueError("Pool address cannot be empty")
    
    if not pool_config.pool_address.startswith("0x"):
        raise ValueError(f"Invalid pool address format: {pool_config.pool_address}")
    
    if len(pool_config.pool_address) != 42:
        raise ValueError(f"Pool address must be 42 characters: {pool_config.pool_address}")
    
    if (pool_config.network_id) != 1:
        raise ValueError(f"Invalid network ID: {pool_config.network_id}")
    
    if (pool_config.network) != "Ethereum Mainnet":
        raise ValueError(f"Invalid network: {pool_config.network}")
    
    if pool_config.dex_protocol != "Uniswap V3":
        raise ValueError(f"Invalid DEX protocol: {pool_config.dex_protocol}")
    
    return True