#pragma once

#include <string>
#include <vector>
#include <deque>
#include "../ingestion/data_loader.h"

// ============================================================================
// METRICS CALCULATOR
// Computes core AMM metrics from raw swap and liquidity events within a
// single time window. Stateless per-window calculations live as free
// functions. Rolling state that must persist across windows is held in
// RollingVolatilityBuffer, one instance per pool.
//
// Responsibilities:
//   - Time-weighted average price (TWAP) from swap events
//   - OHLC price metrics
//   - Directional volume (buy vs sell pressure)
//   - Rolling volatility of log returns across a configurable trailing window
//   - Median price
//
// NOT responsible for:
//   - Feature engineering (trade flow imbalance, IL, liquidity utilisation)
//     → see feature_engineer.h
//   - Tick-level pool state reconstruction
//     → see pool_state.h
// ============================================================================

namespace engine {

// ----------------------------------------------------------------------------
// WINDOW PRICE METRICS
// All price values derived from swaps within a single time window.
// ----------------------------------------------------------------------------

struct WindowPriceMetrics {
    double twap;           // Time-weighted average price across the window
    double open_price;     // Price of the first swap in the window
    double close_price;    // Price of the last swap in the window
    double high_price;     // Maximum instantaneous price observed
    double low_price;      // Minimum instantaneous price observed
    double median_price;   // Median of instantaneous prices
    double log_return;     // log(close / open), 0 if no swaps
    double price_range;    // high - low
    int    num_swaps;
};

// ----------------------------------------------------------------------------
// WINDOW VOLUME METRICS
// Directional volume split: buys are swaps where token0 flows in (amount0 > 0),
// sells are swaps where token0 flows out (amount0 < 0). Sign convention
// follows Uniswap V3 event semantics.
// ----------------------------------------------------------------------------

struct WindowVolumeMetrics {
    double total_volume_token0;
    double total_volume_token1;
    double buy_volume_token0;   // Sum of |amount0| where amount0 > 0 (token0 entering pool)
    double sell_volume_token0;  // Sum of |amount0| where amount0 < 0 (token0 leaving pool)
    double buy_volume_token1;
    double sell_volume_token1;
};

// ----------------------------------------------------------------------------
// ROLLING VOLATILITY BUFFER
// Maintains a fixed-length deque of per-window log returns for a single pool.
// Call push() after each window; query volatility() at any time.
// One instance should be created per pool and kept alive across the full
// aggregation pass — this is what makes volatility "rolling" rather than
// recomputed fresh each window.
// ----------------------------------------------------------------------------

class RollingVolatilityBuffer {
public:
    explicit RollingVolatilityBuffer(size_t window_count);

    // Add the log return from the most recently completed window.
    void push(double log_return);

    // Standard deviation of log returns currently in the buffer.
    // Returns 0.0 if fewer than 2 observations are present.
    double volatility() const;

    // Number of observations currently held (ramps up to window_count).
    size_t size() const;

private:
    size_t              capacity_;
    std::deque<double>  returns_;   // oldest at front, newest at back
};

// ----------------------------------------------------------------------------
// FREE FUNCTIONS — stateless, operate on events from a single window
// ----------------------------------------------------------------------------

// Compute TWAP and OHLC from swap events in [window_start, window_end).
// Weights each price observation by the fraction of the window it persists:
//   weight_i = (t_{i+1} - t_i) / window_duration
// The final observation is held until window_end.
WindowPriceMetrics compute_price_metrics(
    const std::vector<SwapEvent>& window_swaps,
    uint64_t window_start,
    uint64_t window_end);

// Compute directional volume from swap events in the window.
WindowVolumeMetrics compute_volume_metrics(
    const std::vector<SwapEvent>& window_swaps);

// Median of a vector of values. Takes by value (sorts internally).
double calculate_median(std::vector<double> values);

} // namespace engine