"""
GraphQL Queries for Uniswap V3 data extraction
All query definitions in one place
"""


class UniswapQueries:
    """Collection of GraphQL queries for Uniswap V3 data"""
    
    @staticmethod
    def get_swaps_query(include_enriched: bool = True) -> str:
        """
        Get swaps query with optional enriched data
        
        Args:
            include_enriched: Include USD values and calculated prices
            
        Returns:
            GraphQL query string
        """
        enriched_fields = """
              amountUsd
              priceUsd
              price0
              price1
        """ if include_enriched else ""
        
        return f"""
        query GetSwaps($poolAddress: String!, $limit: Int!, $cursor: String) {{
          swaps(
            poolAddress: $poolAddress
            limit: $limit
            cursor: $cursor
          ) {{
            items {{
              timestamp
              transactionHash
              blockNumber
              token0 {{
                address
                symbol
                name
              }}
              token1 {{
                address
                symbol
                name
              }}
              amount0
              amount1
              sender
              recipient{enriched_fields}
            }}
            cursor
          }}
        }}
        """
    
    @staticmethod
    def get_liquidity_events_query(include_enriched: bool = True) -> str:
        """
        Get liquidity events (mints/burns) query
        
        Args:
            include_enriched: Include USD values
            
        Returns:
            GraphQL query string
        """
        enriched_fields = """
              amountUsd
        """ if include_enriched else ""
        
        return f"""
        query GetLiquidityEvents($poolAddress: String!, $limit: Int!, $cursor: String) {{
          events(
            poolAddress: $poolAddress
            limit: $limit
            cursor: $cursor
            eventTypes: [Mint, Burn]
          ) {{
            items {{
              timestamp
              transactionHash
              blockNumber
              eventType
              token0 {{
                address
                symbol
                name
              }}
              token1 {{
                address
                symbol
                name
              }}
              amount0
              amount1
              sender
              owner
              liquidity
              tickLower
              tickUpper{enriched_fields}
            }}
            cursor
          }}
        }}
        """
    
    @staticmethod
    def get_pool_stats_query() -> str:
        """
        Get current pool statistics and reserves
        
        Returns:
            GraphQL query string
        """
        return """
        query GetPoolStats($poolAddress: String!, $networkId: Int!) {
          getPoolByAddress(address: $poolAddress, networkId: $networkId) {
            address
            token0 {
              address
              symbol
              name
              decimals
            }
            token1 {
              address
              symbol
              name
              decimals
            }
            liquidity
            sqrtPrice
            tick
            reserve0
            reserve1
            reserveUsd
            volumeUsd24h
            feeTier
            createdAt
          }
        }
        """