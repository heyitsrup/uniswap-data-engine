#pragma once

#include <string>
#include <cstdint>

// ============================================================================
// POOL METRICS
// One record per pool per time window. This is the output row written to CSV
// and consumed as the RL environment state.
//
// Fields are grouped by source module:
//   - Window identity        (set by time_windowing)
//   - Price metrics          (from metrics_calculator::WindowPriceMetrics)
//   - Volume metrics         (from metrics_calculator::WindowVolumeMetrics)
//   - Liquidity accounting   (accumulated from raw events in time_windowing)
//   - Pool state snapshot    (from pool_state::PoolStateSnapshot)
//   - Engineered features    (from feature_engineer::EngineeredFeatures)
// ============================================================================

struct PoolMetrics {

    // --- Window identity ---
    std::string pool_id;
    uint64_t    window_start;
    uint64_t    window_end;

    // --- Price metrics (metrics_calculator) ---
    double  twap;
    double  open_price;
    double  close_price;
    double  high_price;
    double  low_price;
    double  median_price;
    double  log_return;
    double  price_range;
    int     num_swaps;

    // --- Volume metrics (metrics_calculator) ---
    double  total_volume_token0;
    double  total_volume_token1;
    double  buy_volume_token0;
    double  sell_volume_token0;
    double  buy_volume_token1;
    double  sell_volume_token1;

    // --- Liquidity accounting (raw event accumulation) ---
    double  net_liquidity_token0;
    double  net_liquidity_token1;
    double  total_liquidity_added_token0;
    double  total_liquidity_removed_token0;
    double  total_liquidity_added_token1;
    double  total_liquidity_removed_token1;
    int     num_liquidity_events;
    int     num_mints;
    int     num_burns;
    double  tick_range_avg;         // Average tick width of positions in this window

    // --- Pool state snapshot (pool_state) ---
    int64_t current_tick;
    double  current_price;          // Price reconstructed from tick (cross-check vs twap)
    int     total_open_positions;   // All open positions at end of window
    int     in_range_positions;     // Positions actively earning fees

    // --- Engineered features (feature_engineer) — RL state inputs ---
    double  rolling_volatility;     // Feature 1: rolling std dev of log returns
    double  trade_flow_imbalance;   // Feature 2: (buy - sell) / total in [-1, 1]
    double  liquidity_utilisation;  // Feature 3: fraction of positions in-range
    double  impermanent_loss;       // Feature 4: closed-form IL estimate <= 0
};