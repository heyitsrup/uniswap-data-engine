class CodexQueries:
    """Collection of GraphQL queries for Codex API"""

    @staticmethod
    def get_swaps_events_query() -> str:
        # enriched_fields = """
        #           priceUsd
        #           priceUsdTotal
        #           priceBaseToken
        #           priceBaseTokenTotal
        # """

        enriched_fields = ""
        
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
    def get_liquidity_events_query() -> str:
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
