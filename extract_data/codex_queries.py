"""
GraphQL Queries for Codex API (formerly Defined.fi)
All query definitions for DEX data extraction
"""


class CodexQueries:
    """Collection of GraphQL queries for Codex API"""
    
    @staticmethod
    def get_token_events_query(include_enriched: bool = True, event_types: list = None) -> str:
        """
        Get token events query (swaps, mints, burns) using Codex API
        
        Args:
            include_enriched: Include USD values and calculated prices
            event_types: List of event types to filter (e.g., ['Swap'], ['Mint', 'Burn'])
                        If None, returns all events
            
        Returns:
            GraphQL query string
        """
        # Enriched fields for swaps
        enriched_swap_fields = """
                  priceUsd
                  priceUsdTotal
                  priceBaseToken
                  priceBaseTokenTotal
                  token0SwapValueUsd
                  token1SwapValueUsd
        """ if include_enriched else ""
        
        # Build event display type filter if specific types requested
        event_filter = ""
        if event_types:
            # Map event types to display types
            display_types = []
            if 'Swap' in event_types:
                display_types.extend(['Buy', 'Sell'])
            if 'Mint' in event_types:
                display_types.append('Mint')
            if 'Burn' in event_types:
                display_types.append('Burn')
            
            if display_types:
                types_str = ', '.join(display_types)
                event_filter = f"eventDisplayType: [{types_str}]"
        
        return f"""
        query GetTokenEvents($address: String!, $networkId: Int!, $limit: Int!, $cursor: String) {{
          getTokenEvents(
            query: {{
              address: $address
              networkId: $networkId
              {event_filter}
            }}
            limit: $limit
            cursor: $cursor
            direction: DESC
          ) {{
            items {{
              id
              address
              blockNumber
              blockHash
              transactionHash
              transactionIndex
              logIndex
              timestamp
              maker
              eventType
              eventDisplayType
              quoteToken
              liquidityToken
              token0Address
              token1Address
              data {{
                ... on SwapEventData {{
                  type
                  amount0
                  amount1
                  amount0In
                  amount0Out
                  amount1In
                  amount1Out
                  amountNonLiquidityToken{enriched_swap_fields}
                }}
                ... on MintEventData {{
                  type
                  amount0
                  amount1
                  amount0Shifted
                  amount1Shifted
                  tickLower
                  tickUpper
                }}
                ... on BurnEventData {{
                  type
                  amount0
                  amount1
                  amount0Shifted
                  amount1Shifted
                  tickLower
                  tickUpper
                }}
              }}
            }}
            cursor
          }}
        }}
        """
    
    @staticmethod
    def get_swaps_only_query(include_enriched: bool = True) -> str:
        """
        Get only swap events using Codex API
        
        Args:
            include_enriched: Include USD values and calculated prices
            
        Returns:
            GraphQL query string
        """
        enriched_fields = """
                  priceUsd
                  priceUsdTotal
                  priceBaseToken
                  priceBaseTokenTotal
                  token0SwapValueUsd
                  token1SwapValueUsd
        """ if include_enriched else ""
        
        return f"""
        query GetSwaps($address: String!, $networkId: Int!, $limit: Int!, $cursor: String) {{
          getTokenEvents(
            query: {{
              address: $address
              networkId: $networkId
              eventDisplayType: [Buy, Sell]
            }}
            limit: $limit
            cursor: $cursor
            direction: DESC
          ) {{
            items {{
              id
              address
              blockNumber
              blockHash
              transactionHash
              transactionIndex
              logIndex
              timestamp
              maker
              eventType
              eventDisplayType
              quoteToken
              liquidityToken
              token0Address
              token1Address
              data {{
                ... on SwapEventData {{
                  type
                  amount0
                  amount1
                  amount0In
                  amount0Out
                  amount1In
                  amount1Out
                  amountNonLiquidityToken{enriched_fields}
                }}
              }}
            }}
            cursor
          }}
        }}
        """
    
    @staticmethod
    def get_liquidity_events_query(include_enriched: bool = True) -> str:
        """
        Get liquidity events (mints and burns) using Codex API
        
        Args:
            include_enriched: Include USD values (currently minimal for mints/burns)
            
        Returns:
            GraphQL query string
        """
        return """
        query GetLiquidityEvents($address: String!, $networkId: Int!, $limit: Int!, $cursor: String) {
          getTokenEvents(
            query: {
              address: $address
              networkId: $networkId
              eventDisplayType: [Mint, Burn]
            }
            limit: $limit
            cursor: $cursor
            direction: DESC
          ) {
            items {
              id
              address
              blockNumber
              blockHash
              transactionHash
              transactionIndex
              logIndex
              timestamp
              maker
              eventType
              eventDisplayType
              quoteToken
              liquidityToken
              token0Address
              token1Address
              data {
                ... on MintEventData {
                  type
                  amount0
                  amount1
                  amount0Shifted
                  amount1Shifted
                  tickLower
                  tickUpper
                }
                ... on BurnEventData {
                  type
                  amount0
                  amount1
                  amount0Shifted
                  amount1Shifted
                  tickLower
                  tickUpper
                }
              }
            }
            cursor
          }
        }
        """
    
    @staticmethod
    def get_pair_metadata_query() -> str:
        """
        Get current pair/pool metadata and statistics
        
        Returns:
            GraphQL query string
        """
        return """
        query GetPairMetadata($address: String!, $networkId: Int!) {
          filterPairs(
            filters: {
              address: [$address]
              network: [$networkId]
            }
          ) {
            results {
              address
              networkId
              exchangeHash
              fee
              token0
              token1
              liquidity
              liquidityToken
              quoteToken
              price
              priceChange1
              priceChange4
              priceChange12
              priceChange24
              buyVolume1
              buyVolume4
              buyVolume12
              buyVolume24
              sellVolume1
              sellVolume4
              sellVolume12
              sellVolume24
              volume1
              volume4
              volume12
              volume24
              volumeChange1
              volumeChange4
              volumeChange12
              volumeChange24
              txnCount1
              txnCount4
              txnCount12
              txnCount24
              createdAt
            }
          }
        }
        """