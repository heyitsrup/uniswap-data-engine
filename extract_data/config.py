from typing import NamedTuple

class PoolConfig(NamedTuple):
    pool_name: str
    pool_address: str
    token0_decimals: int
    token1_decimals: int
    network: str
    network_id: int
    dex_protocol: str
    description: str

POOL_TO_EXTRACT = PoolConfig(
    pool_name="USDC_ETH_005",
    pool_address="0x88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640",
    token0_decimals = 6,  # USDC
    token1_decimals = 18, # ETH
    network="Ethereum Mainnet",
    network_id=1,
    dex_protocol="Uniswap V3",
    description="USDC/ETH 0.05% fee tier"
)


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