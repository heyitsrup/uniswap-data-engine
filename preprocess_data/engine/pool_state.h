#pragma once

#include <cstdint>
#include <string>
#include <vector>
#include <map>
#include "../ingestion/data_loader.h"

// ============================================================================
// POOL STATE
// Reconstructs and maintains the tick-level state of a single Uniswap V3
// pool by replaying its event history in chronological order.
//
// This module exists because current_price_tick — required by feature_engineer
// to compute liquidity utilisation — cannot be derived from a single window
// in isolation. It is a running quantity updated by every swap event and must
// be tracked continuously from the first observed event.
//
// Responsibilities:
//   - Track the current active price tick from swap events
//   - Maintain the set of open liquidity positions (mint/burn accounting)
//   - Provide a snapshot of pool state at the end of each window for
//     consumption by feature_engineer
//
// NOT responsible for:
//   - Any feature computation — that belongs in feature_engineer
//   - Any metric computation — that belongs in metrics_calculator
//   - Anything beyond state that persists across window boundaries
//
// Uniswap V3 tick mechanics:
//   price = 1.0001 ^ tick
//   tick  = floor(log(price) / log(1.0001))
//   sqrtPriceX96 encodes sqrt(price) as a Q64.96 fixed-point integer.
//   We approximate tick from the swap price ratio rather than sqrtPriceX96
//   since sqrtPriceX96 is not present in the ingested CSV data.
// ============================================================================

namespace engine {

// ----------------------------------------------------------------------------
// LIQUIDITY POSITION
// Represents a single open LP position in the pool. Positions are keyed by
// (maker address, tick_lower, tick_upper) — the same triple used by the
// Uniswap V3 contract to identify a position. Burns decrement against this
// key; when amount reaches zero the position is removed.
// ----------------------------------------------------------------------------

struct LiquidityPosition {
    std::string maker;
    int64_t     tick_lower;
    int64_t     tick_upper;
    double      amount0;     // Cumulative token0 contributed (net of burns)
    double      amount1;     // Cumulative token1 contributed (net of burns)
};

// ----------------------------------------------------------------------------
// POOL STATE SNAPSHOT
// Immutable view of pool state at a point in time, handed to feature_engineer
// at the end of each window. Decouples the mutable PoolState from downstream
// consumers that should only read, not modify.
// ----------------------------------------------------------------------------

struct PoolStateSnapshot {
    int64_t     current_tick;           // Active price tick at snapshot time
    double      current_price;          // Reconstructed price from current_tick
    int         total_open_positions;   // Number of active LP positions
    int         in_range_positions;     // Positions satisfying tick_lower <= current_tick < tick_upper
    double      total_liquidity_token0; // Sum of token0 across all open positions
    double      total_liquidity_token1; // Sum of token1 across all open positions
};

// ----------------------------------------------------------------------------
// POOL STATE
// Stateful object — one instance per pool, kept alive for the entire
// aggregation pass. The aggregator calls apply_swap() and apply_liquidity()
// for every event in chronological order, then snapshot() at each window
// boundary to hand state to feature_engineer.
// ----------------------------------------------------------------------------

class PoolState {
public:
    explicit PoolState(const std::string& pool_id);

    // -----------------------------------------------------------------------
    // EVENT REPLAY — call once per event, strictly in chronological order
    // -----------------------------------------------------------------------

    // Update current_tick from a swap event.
    // Derives tick from the swap price ratio using:
    //   tick = floor(log(|amount1| / |amount0|) / log(1.0001))
    // No-op if amounts are zero or price is non-finite.
    void apply_swap(const SwapEvent& swap);

    // Apply a mint or burn to the open position set.
    // Mint: creates or adds to the position keyed by (maker, tick_lower, tick_upper).
    // Burn: subtracts from the position; removes it when net amount reaches zero.
    void apply_liquidity(const LiquidityEvent& event);

    // -----------------------------------------------------------------------
    // SNAPSHOT — call at the end of each window
    // -----------------------------------------------------------------------

    // Return an immutable snapshot of current state for feature_engineer.
    PoolStateSnapshot snapshot() const;

    // -----------------------------------------------------------------------
    // ACCESSORS
    // -----------------------------------------------------------------------

    int64_t     current_tick()  const { return current_tick_; }
    double      current_price() const { return current_price_; }
    std::string pool_id()       const { return pool_id_; }

private:
    std::string pool_id_;
    int64_t     current_tick_;
    double      current_price_;

    // Position registry: key = "maker:tick_lower:tick_upper"
    // Using a map rather than unordered_map for deterministic iteration order,
    // which matters when summing liquidity totals reproducibly.
    std::map<std::string, LiquidityPosition> positions_;

    // Internal helpers
    static int64_t price_to_tick(double price);
    static std::string position_key(const std::string& maker,
                                    int64_t tick_lower,
                                    int64_t tick_upper);
};

// ----------------------------------------------------------------------------
// BATCH HELPER
// Applies all events for a single pool up to (but not including) window_end,
// advancing the PoolState to the correct position before snapshot() is called.
// The aggregator calls this once per window rather than managing the event
// cursor itself.
// ----------------------------------------------------------------------------

void advance_pool_state(
    PoolState&                          state,
    const std::vector<SwapEvent>&       all_pool_swaps,
    const std::vector<LiquidityEvent>&  all_pool_liquidity,
    uint64_t                            window_start,
    uint64_t                            window_end,
    size_t&                             swap_cursor,      // in/out: index of next unprocessed swap
    size_t&                             liquidity_cursor  // in/out: index of next unprocessed liquidity event
);

} // namespace engine