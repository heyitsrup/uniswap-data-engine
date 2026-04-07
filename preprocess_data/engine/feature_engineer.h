#pragma once

#include <string>
#include <vector>
#include "metrics_calculator.h"
#include "../ingestion/data_loader.h"

// ============================================================================
// FEATURE ENGINEER
// Produces the four engineered features described in Table 3.1 of the
// methodology. These features are the primary inputs to the RL environment
// and are computed per-pool per-window from outputs of metrics_calculator
// and raw liquidity events.
//
// Feature                  | Source inputs
// -------------------------|--------------------------------------------------
// Volatility (rolling)     | RollingVolatilityBuffer (from metrics_calculator)
// Trade Flow Imbalance     | WindowVolumeMetrics     (from metrics_calculator)
// Liquidity Utilisation    | LiquidityEvent tick data + current pool price
// Impermanent Loss         | WindowPriceMetrics open/close price ratio
//
// Design: all four features are stateless given their inputs, so they are
// free functions. The RollingVolatilityBuffer is stateful but lives in
// metrics_calculator and is passed in by reference — feature_engineer does
// not own it.
// ============================================================================

namespace engine {

// ----------------------------------------------------------------------------
// ENGINEERED FEATURE SET
// One instance produced per pool per time window. This is what gets written
// to the output CSV and consumed as the RL state representation.
// ----------------------------------------------------------------------------

struct EngineeredFeatures {

    // --- Feature 1: Volatility ---
    // Rolling standard deviation of log returns over the trailing N windows.
    // Interpretability: primary risk signal for impermanent loss exposure,
    // since IL is a convex function of price divergence.
    double rolling_volatility;

    // --- Feature 2: Trade Flow Imbalance ---
    // (buy_volume - sell_volume) / total_volume, in [-1, 1].
    //   +1 = entirely one-sided buying pressure
    //   -1 = entirely one-sided selling pressure
    //    0 = balanced two-sided flow
    // Persistent directional pressure signals potential price movement toward
    // position boundaries, reducing fee accrual opportunities.
    double trade_flow_imbalance;

    // --- Feature 3: Liquidity Utilisation ---
    // Fraction of total deposited liquidity whose tick range brackets the
    // current price tick. Only in-range positions earn fees.
    // Range: [0, 1]. 1.0 = all capital is actively earning.
    // Directly measures capital efficiency at the pool level.
    double liquidity_utilisation;

    // --- Feature 4: Impermanent Loss Estimate ---
    // Closed-form IL from the price ratio r = close_price / open_price:
    //   IL = 2*sqrt(r) / (1 + r) - 1
    // Negative by convention (it is a loss). Zero if no price movement.
    // Retrospective measure of loss under historical conditions; serves as
    // a signal for anticipating future exposure.
    double impermanent_loss;
};

// ----------------------------------------------------------------------------
// FREE FUNCTIONS
// ----------------------------------------------------------------------------

// Feature 1: extract rolling volatility directly from the buffer.
// Call after pushing the current window's log_return into the buffer.
double compute_rolling_volatility(const RollingVolatilityBuffer& buffer);

// Feature 2: trade flow imbalance from directional volume.
// Returns 0.0 if total volume is zero (no swaps in window).
double compute_trade_flow_imbalance(const WindowVolumeMetrics& volume);

// Feature 3: liquidity utilisation.
// current_price_tick: the active tick at the end of this window.
// window_liquidity_events: all mint/burn events in this window.
// Positions are approximated as equal-weight; a more precise implementation
// would track actual liquidity amounts per position (requires pool_state).
double compute_liquidity_utilisation(
    int64_t current_price_tick,
    const std::vector<LiquidityEvent>& window_liquidity_events);

// Feature 4: closed-form impermanent loss from price ratio.
// Uses open and close price from the current window.
// Returns 0.0 if open_price is zero or no price movement occurred.
double compute_impermanent_loss(const WindowPriceMetrics& price_metrics);

// Convenience: compute all four features in one call.
EngineeredFeatures compute_all_features(
    const RollingVolatilityBuffer&      vol_buffer,
    const WindowVolumeMetrics&          volume,
    const WindowPriceMetrics&           price,
    int64_t                             current_price_tick,
    const std::vector<LiquidityEvent>&  window_liquidity_events);

} // namespace engine