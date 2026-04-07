#pragma once

#include <string>
#include <vector>
#include <map>
#include <cstdint>
#include "../ingestion/data_loader.h"
#include "pool_metrics.h"

// ============================================================================
// TIME WINDOWING
// Orchestrates the aggregation pass: partitions events into fixed-duration
// windows and coordinates the engine modules to produce one PoolMetrics
// record per pool per window.
//
// This module is a coordinator — it contains no metric or feature computation
// of its own. All calculations are delegated:
//
//   advance_pool_state()      → pool_state.h    (tick reconstruction)
//   compute_price_metrics()   → metrics_calculator.h  (TWAP, OHLC)
//   compute_volume_metrics()  → metrics_calculator.h  (directional volume)
//   compute_all_features()    → feature_engineer.h    (Table 3.1 features)
//
// One RollingVolatilityBuffer and one PoolState are created per pool at the
// start of that pool's aggregation pass and kept alive across all windows.
// ============================================================================

namespace aggregator {

// Configuration passed to aggregate_by_time_windows
struct AggregationConfig {
    uint64_t window_size_seconds  = 3600;   // Default: 1-hour windows
    size_t   volatility_lookback  = 24;     // Rolling vol buffer: trailing N windows
    uint64_t max_windows_per_pool = 100000; // Safety cap
};

// Run the full aggregation pass over all pools.
// Returns a map of pool_id → ordered vector of PoolMetrics (one per window).
std::map<std::string, std::vector<PoolMetrics>> aggregate_by_time_windows(
    const std::vector<SwapEvent>&       swaps,
    const std::vector<LiquidityEvent>&  liquidity_events,
    const AggregationConfig&            config);

} // namespace aggregator