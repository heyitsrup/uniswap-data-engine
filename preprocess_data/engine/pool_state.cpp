#include "pool_state.h"

#include <cmath>
#include <iostream>
#include <algorithm>

using namespace std;

namespace engine {

// ============================================================================
// CONSTANTS
// ============================================================================

// Uniswap V3 tick spacing formula: price = 1.0001 ^ tick
// Therefore: tick = log(price) / log(1.0001)
static constexpr double LOG_TICK_BASE = 9.999500033330834e-05; // log(1.0001)

// Minimum meaningful amount to treat as non-zero (avoids log(0))
static constexpr double AMOUNT_EPSILON = 1e-18;

// ============================================================================
// INTERNAL HELPERS
// ============================================================================

// Derive the active price tick from a price value.
// Uniswap V3: tick = floor(log(price) / log(1.0001))
// The floor is important: tick N is active for all prices in
// [1.0001^N, 1.0001^(N+1)), so we always round down.
int64_t PoolState::price_to_tick(double price) {
    if (price <= 0.0 || !isfinite(price)) return 0;
    double raw_tick = log(price) / LOG_TICK_BASE;
    if (!isfinite(raw_tick)) return 0;
    return static_cast<int64_t>(floor(raw_tick));
}

// Composite key that uniquely identifies an LP position in Uniswap V3.
// The contract uses (owner, tickLower, tickUpper) as the position key —
// we reproduce this as a string for use in the positions_ map.
string PoolState::position_key(const string& maker,
                               int64_t tick_lower,
                               int64_t tick_upper) {
    return maker + ":" + to_string(tick_lower) + ":" + to_string(tick_upper);
}

// ============================================================================
// POOL STATE — CONSTRUCTION
// ============================================================================

PoolState::PoolState(const string& pool_id)
    : pool_id_(pool_id)
    , current_tick_(0)
    , current_price_(0.0)
{}

// ============================================================================
// POOL STATE — EVENT REPLAY
// ============================================================================

void PoolState::apply_swap(const SwapEvent& swap) {
    // Guard: need both amounts to reconstruct price
    if (abs(swap.amount0) < AMOUNT_EPSILON ||
        abs(swap.amount1) < AMOUNT_EPSILON) {
        return;
    }

    double price = abs(swap.amount1) / abs(swap.amount0);
    if (!isfinite(price) || price <= 0.0) return;

    // Update running price and derive tick
    current_price_ = price;
    current_tick_  = price_to_tick(price);
}

void PoolState::apply_liquidity(const LiquidityEvent& event) {
    // Validate tick range — malformed events can arrive with inverted ticks
    if (event.tick_lower >= event.tick_upper) {
        cerr << "[pool_state] Warning: invalid tick range ["
             << event.tick_lower << ", " << event.tick_upper
             << ") in event " << event.transaction_hash
             << " — skipping\n";
        return;
    }

    string key = position_key(event.maker, event.tick_lower, event.tick_upper);
    bool is_mint = (event.event_type == "mint" ||
                    event.event_display_type == "Mint");
    bool is_burn = (event.event_type == "burn" ||
                    event.event_display_type == "Burn");

    if (is_mint) {
        // Add to or create position
        auto& pos        = positions_[key]; // default-initialises if new
        pos.maker        = event.maker;
        pos.tick_lower   = event.tick_lower;
        pos.tick_upper   = event.tick_upper;
        pos.amount0     += abs(event.amount0);
        pos.amount1     += abs(event.amount1);

    } else if (is_burn) {
        auto it = positions_.find(key);
        if (it == positions_.end()) {
            // Burn with no matching mint — can occur at dataset boundaries
            // when the position was opened before our data collection window.
            // Create a zero-amount record so subsequent burns still decrement.
            auto& pos      = positions_[key];
            pos.maker      = event.maker;
            pos.tick_lower = event.tick_lower;
            pos.tick_upper = event.tick_upper;
            pos.amount0    = 0.0;
            pos.amount1    = 0.0;
        }

        auto& pos    = positions_[key];
        pos.amount0 -= abs(event.amount0);
        pos.amount1 -= abs(event.amount1);

        // Remove position when fully withdrawn.
        // Use a small epsilon rather than exact zero to handle floating-point
        // residuals from repeated add/subtract cycles.
        if (pos.amount0 < AMOUNT_EPSILON && pos.amount1 < AMOUNT_EPSILON) {
            positions_.erase(key);
        }
    }
    // Any other event_type is silently ignored — not a state-modifying event
}

// ============================================================================
// POOL STATE — SNAPSHOT
// ============================================================================

PoolStateSnapshot PoolState::snapshot() const {
    PoolStateSnapshot snap{};
    snap.current_tick  = current_tick_;
    snap.current_price = current_price_;

    for (const auto& [key, pos] : positions_) {
        snap.total_open_positions++;
        snap.total_liquidity_token0 += pos.amount0;
        snap.total_liquidity_token1 += pos.amount1;

        // Uniswap V3 in-range condition:
        // tick_lower <= current_tick < tick_upper
        if (current_tick_ >= pos.tick_lower &&
            current_tick_ <  pos.tick_upper) {
            snap.in_range_positions++;
        }
    }

    return snap;
}

// ============================================================================
// BATCH HELPER — ADVANCE POOL STATE TO END OF WINDOW
// ============================================================================
// The aggregator maintains two cursors (one for swaps, one for liquidity) that
// advance monotonically across the full event sequence. This avoids re-scanning
// events already processed in prior windows — O(n) total across all windows
// rather than O(n * windows).
//
// Events are interleaved by timestamp: within each window, swap and liquidity
// events are applied in strict chronological order so that the tick is always
// up to date when a mint/burn is processed.

void advance_pool_state(
    PoolState&                         state,
    const vector<SwapEvent>&           all_pool_swaps,
    const vector<LiquidityEvent>&      all_pool_liquidity,
    uint64_t                           window_start,
    uint64_t                           window_end,
    size_t&                            swap_cursor,
    size_t&                            liquidity_cursor)
{
    // Walk both event streams simultaneously, always processing the
    // chronologically earlier event next (merge of two sorted sequences).

    while (true) {
        // Determine which stream has the next event in this window
        bool have_swap = (swap_cursor < all_pool_swaps.size() &&
                          all_pool_swaps[swap_cursor].timestamp < window_end);
        bool have_liq  = (liquidity_cursor < all_pool_liquidity.size() &&
                          all_pool_liquidity[liquidity_cursor].timestamp < window_end);

        if (!have_swap && !have_liq) break; // No more events in this window

        if (have_swap && have_liq) {
            // Both streams have events — process the earlier one
            uint64_t swap_ts = all_pool_swaps[swap_cursor].timestamp;
            uint64_t liq_ts  = all_pool_liquidity[liquidity_cursor].timestamp;

            if (swap_ts <= liq_ts) {
                state.apply_swap(all_pool_swaps[swap_cursor++]);
            } else {
                state.apply_liquidity(all_pool_liquidity[liquidity_cursor++]);
            }
        } else if (have_swap) {
            state.apply_swap(all_pool_swaps[swap_cursor++]);
        } else {
            state.apply_liquidity(all_pool_liquidity[liquidity_cursor++]);
        }
    }
}

} // namespace engine