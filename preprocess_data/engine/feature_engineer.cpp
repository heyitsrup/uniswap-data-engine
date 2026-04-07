#include "feature_engineer.h"

#include <cmath>
#include <iostream>
#include <numeric>

using namespace std;

namespace engine {

// ============================================================================
// FEATURE 1 — ROLLING VOLATILITY
// ============================================================================
// The buffer already holds the rolling window of log returns and computes
// std dev internally. This function is a named pass-through so the call site
// in the aggregator reads semantically as a feature computation, not a raw
// buffer query.

double compute_rolling_volatility(const RollingVolatilityBuffer& buffer) {
    return buffer.volatility();
}

// ============================================================================
// FEATURE 2 — TRADE FLOW IMBALANCE
// ============================================================================
// Normalised directional asymmetry of swap volume within the window.
//
// Formula: (buy_volume - sell_volume) / total_volume
//
// Using token0 as the reference direction, consistent with the sign
// convention established in metrics_calculator:
//   buy_volume_token0  = sum of |amount0| where amount0 > 0
//   sell_volume_token0 = sum of |amount0| where amount0 < 0
//
// The result is in [-1, +1]:
//   +1 means all swaps were in the buy direction (token0 flowing into pool)
//   -1 means all swaps were sells
//    0 means perfectly balanced two-sided flow
//
// Persistent one-sided pressure is theoretically associated with price drift
// toward position boundaries, which reduces in-range fee accrual.

double compute_trade_flow_imbalance(const WindowVolumeMetrics& volume) {
    if (volume.total_volume_token0 < 1e-18) {
        return 0.0; // No swaps in this window — imbalance is undefined, treat as neutral
    }

    double imbalance = (volume.buy_volume_token0 - volume.sell_volume_token0)
                       / volume.total_volume_token0;

    // Clamp to [-1, 1] to guard against floating-point rounding at boundaries
    return max(-1.0, min(1.0, imbalance));
}

// ============================================================================
// FEATURE 3 — LIQUIDITY UTILISATION
// ============================================================================
// Fraction of liquidity positions in this window whose tick range brackets
// the current price tick. Only positions satisfying:
//   tick_lower <= current_price_tick < tick_upper
// are actively earning fees.
//
// Formula: in_range_count / total_positions
//
// Approximation note: this implementation weights each position equally
// (by count). A precise computation would weight by the liquidity amount
// of each position, which requires pool_state to track per-position
// liquidity quantities. This approximation is valid as a first-order
// signal and is explicitly noted in the methodology as a tunable component.
//
// Returns 0.0 if no liquidity positions exist in the window.
// Returns 1.0 if all positions are in range.

double compute_liquidity_utilisation(
    int64_t current_price_tick,
    const vector<LiquidityEvent>& window_liquidity_events)
{
    if (window_liquidity_events.empty()) {
        return 0.0;
    }

    int total_positions  = 0;
    int in_range_count   = 0;

    for (const auto& event : window_liquidity_events) {
        // Only count mint events — burns represent removed positions
        // that no longer contribute liquidity to the pool.
        if (event.event_type != "mint" && event.event_display_type != "Mint") {
            continue;
        }

        total_positions++;

        // Uniswap V3 in-range condition:
        // A position earns fees when current tick satisfies:
        //   tick_lower <= current_tick < tick_upper
        if (current_price_tick >= event.tick_lower &&
            current_price_tick <  event.tick_upper) {
            in_range_count++;
        }
    }

    if (total_positions == 0) {
        return 0.0; // No mint events — no active positions to assess
    }

    return static_cast<double>(in_range_count) /
           static_cast<double>(total_positions);
}

// ============================================================================
// FEATURE 4 — IMPERMANENT LOSS ESTIMATE
// ============================================================================
// Closed-form IL formula for a standard constant-product AMM position,
// applied retrospectively over the window using the open-to-close price ratio.
//
// Let r = close_price / open_price (price ratio over the window).
//
// The value of a held LP position relative to simply holding the tokens is:
//   IL = 2*sqrt(r) / (1 + r) - 1
//
// Properties:
//   - IL = 0   when r = 1 (no price change)
//   - IL < 0   for all r != 1 (always a loss relative to holding)
//   - IL = -1  as r → 0 or r → ∞ (maximum loss)
//   - IL ≈ -0.006 for a 10% price move (r = 1.1 or 0.9)
//   - IL ≈ -0.057 for a 50% price move
//
// This is a retrospective estimate — it tells us what IL was incurred
// during this window assuming a position was held at the opening price.
// It serves as a trailing signal for anticipating future exposure.
//
// Returns 0.0 if open_price is zero or price data is unavailable.

double compute_impermanent_loss(const WindowPriceMetrics& price) {
    if (price.open_price < 1e-18 || price.close_price < 1e-18) {
        return 0.0;
    }

    double r = price.close_price / price.open_price;

    if (!isfinite(r) || r <= 0.0) {
        return 0.0;
    }

    double il = (2.0 * sqrt(r) / (1.0 + r)) - 1.0;

    // IL should always be <= 0; guard against floating-point producing tiny positives
    return min(0.0, il);
}

// ============================================================================
// CONVENIENCE — COMPUTE ALL FOUR FEATURES
// ============================================================================

EngineeredFeatures compute_all_features(
    const RollingVolatilityBuffer&     vol_buffer,
    const WindowVolumeMetrics&         volume,
    const WindowPriceMetrics&          price,
    int64_t                            current_price_tick,
    const vector<LiquidityEvent>&      window_liquidity_events)
{
    EngineeredFeatures f{};

    f.rolling_volatility     = compute_rolling_volatility(vol_buffer);
    f.trade_flow_imbalance   = compute_trade_flow_imbalance(volume);
    f.liquidity_utilisation  = compute_liquidity_utilisation(
                                   current_price_tick,
                                   window_liquidity_events);
    f.impermanent_loss       = compute_impermanent_loss(price);

    return f;
}

} // namespace engine