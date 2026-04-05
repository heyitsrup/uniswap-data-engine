#include "time_windowing.h"
#include "pool_metrics.h"
#include "../engine/metrics_calculator.h"
#include "../engine/feature_engineer.h"
#include "../engine/pool_state.h"

#include <algorithm>
#include <iostream>
#include <limits>
#include <set>
#include <cmath>

using namespace std;

namespace aggregator {

// ============================================================================
// INTERNAL HELPERS
// ============================================================================

// Accumulate raw liquidity event counts and amounts into a PoolMetrics record.
// This is the only computation that lives in the aggregator — it is pure
// bookkeeping (summing signed amounts, counting event types) with no domain
// logic, so it does not belong in the engine.
static void accumulate_liquidity_metrics(
    PoolMetrics&                        metrics,
    const vector<LiquidityEvent>&       window_liq_events)
{
    vector<int64_t> tick_ranges;

    for (const auto& event : window_liq_events) {
        metrics.num_liquidity_events++;

        bool is_mint = (event.event_type == "mint" ||
                        event.event_display_type == "Mint");
        bool is_burn = (event.event_type == "burn" ||
                        event.event_display_type == "Burn");

        if (is_mint) {
            metrics.num_mints++;
            metrics.net_liquidity_token0          += event.amount0;
            metrics.net_liquidity_token1          += event.amount1;
            metrics.total_liquidity_added_token0  += abs(event.amount0);
            metrics.total_liquidity_added_token1  += abs(event.amount1);
        } else if (is_burn) {
            metrics.num_burns++;
            metrics.net_liquidity_token0           -= abs(event.amount0);
            metrics.net_liquidity_token1           -= abs(event.amount1);
            metrics.total_liquidity_removed_token0 += abs(event.amount0);
            metrics.total_liquidity_removed_token1 += abs(event.amount1);
        }

        int64_t range = event.tick_upper - event.tick_lower;
        if (range > 0) tick_ranges.push_back(range);
    }

    if (!tick_ranges.empty()) {
        double sum = 0.0;
        for (int64_t r : tick_ranges) sum += static_cast<double>(r);
        metrics.tick_range_avg = sum / static_cast<double>(tick_ranges.size());
    }
}

// ============================================================================
// MAIN AGGREGATION PASS
// ============================================================================

map<string, vector<PoolMetrics>> aggregate_by_time_windows(
    const vector<SwapEvent>&      swaps,
    const vector<LiquidityEvent>& liquidity_events,
    const AggregationConfig&      config)
{
    if (config.window_size_seconds == 0) {
        throw runtime_error("[aggregator] window_size_seconds cannot be zero");
    }

    map<string, vector<PoolMetrics>> pool_windows;

    // Collect unique pool IDs across both event streams
    set<string> pool_ids;
    for (const auto& s : swaps)           pool_ids.insert(s.pool_id);
    for (const auto& e : liquidity_events) pool_ids.insert(e.pool_id);

    cout << "\n[aggregator] Processing " << pool_ids.size() << " unique pools...\n";

    for (const string& pool_id : pool_ids) {
        cout << "  Pool: " << pool_id << "\n";

        // ----------------------------------------------------------------
        // 1. FILTER AND SORT events for this pool
        // ----------------------------------------------------------------
        vector<SwapEvent>      pool_swaps;
        vector<LiquidityEvent> pool_liq;

        for (const auto& s : swaps)
            if (s.pool_id == pool_id) pool_swaps.push_back(s);
        for (const auto& e : liquidity_events)
            if (e.pool_id == pool_id) pool_liq.push_back(e);

        if (pool_swaps.empty() && pool_liq.empty()) {
            cout << "    No events — skipping\n";
            continue;
        }

        sort(pool_swaps.begin(), pool_swaps.end(),
             [](const SwapEvent& a, const SwapEvent& b) {
                 return a.timestamp < b.timestamp;
             });
        sort(pool_liq.begin(), pool_liq.end(),
             [](const LiquidityEvent& a, const LiquidityEvent& b) {
                 return a.timestamp < b.timestamp;
             });

        // ----------------------------------------------------------------
        // 2. DETERMINE TIME RANGE
        // ----------------------------------------------------------------
        uint64_t min_time = UINT64_MAX;
        uint64_t max_time = 0;

        for (const auto& s : pool_swaps) {
            if (s.timestamp > 0) {
                min_time = min(min_time, s.timestamp);
                max_time = max(max_time, s.timestamp);
            }
        }
        for (const auto& e : pool_liq) {
            if (e.timestamp > 0) {
                min_time = min(min_time, e.timestamp);
                max_time = max(max_time, e.timestamp);
            }
        }

        if (min_time == UINT64_MAX || max_time < min_time) {
            cerr << "    Invalid timestamps — skipping\n";
            continue;
        }

        uint64_t time_span        = max_time - min_time;
        uint64_t estimated_windows = (time_span / config.window_size_seconds) + 1;

        if (estimated_windows > config.max_windows_per_pool) {
            cerr << "    Would create " << estimated_windows
                 << " windows (max " << config.max_windows_per_pool
                 << ") — increase window_size_seconds or max_windows_per_pool\n";
            continue;
        }

        cout << "    Time span: " << time_span << "s"
             << " | Estimated windows: " << estimated_windows << "\n";

        // ----------------------------------------------------------------
        // 3. INITIALISE PER-POOL ENGINE STATE
        // These two objects live outside the window loop and persist across
        // all windows for this pool. This is the key structural change from
        // the original aggregator — state is not reset per window.
        // ----------------------------------------------------------------

        // RollingVolatilityBuffer: accumulates log returns across windows
        engine::RollingVolatilityBuffer vol_buffer(config.volatility_lookback);

        // PoolState: replays events to maintain current tick and open positions
        engine::PoolState pool_state(pool_id);

        // Cursors into the sorted event arrays — advance monotonically,
        // never re-scan events already processed in a prior window.
        size_t swap_cursor = 0;
        size_t liq_cursor  = 0;

        // ----------------------------------------------------------------
        // 4. WINDOW LOOP
        // ----------------------------------------------------------------
        vector<PoolMetrics> windows;
        windows.reserve(static_cast<size_t>(estimated_windows));

        uint64_t window_start = min_time;

        while (window_start <= max_time) {
            uint64_t window_end = window_start + config.window_size_seconds;

            // -- 4a. Slice events belonging to this window --
            // These vectors are passed to stateless engine functions.
            // Pool state advancement uses the cursor pattern separately.
            vector<SwapEvent>      window_swaps;
            vector<LiquidityEvent> window_liq;

            for (const auto& s : pool_swaps)
                if (s.timestamp >= window_start && s.timestamp < window_end)
                    window_swaps.push_back(s);
            for (const auto& e : pool_liq)
                if (e.timestamp >= window_start && e.timestamp < window_end)
                    window_liq.push_back(e);

            // -- 4b. Advance pool state through this window's events --
            // advance_pool_state() uses swap_cursor / liq_cursor internally
            // to avoid re-processing events from prior windows.
            engine::advance_pool_state(
                pool_state, pool_swaps, pool_liq,
                window_start, window_end,
                swap_cursor, liq_cursor);

            engine::PoolStateSnapshot snap = pool_state.snapshot();

            // -- 4c. Compute metrics via engine modules --
            engine::WindowPriceMetrics  price  =
                engine::compute_price_metrics(window_swaps, window_start, window_end);
            engine::WindowVolumeMetrics volume =
                engine::compute_volume_metrics(window_swaps);

            // Push this window's log return into the rolling buffer
            // BEFORE querying volatility, so the current window is included.
            vol_buffer.push(price.log_return);

            // -- 4d. Compute engineered features --
            engine::EngineeredFeatures features =
                engine::compute_all_features(
                    vol_buffer,
                    volume,
                    price,
                    snap.current_tick,
                    window_liq);

            // -- 4e. Assemble PoolMetrics output record --
            PoolMetrics m{};
            m.pool_id      = pool_id;
            m.window_start = window_start;
            m.window_end   = window_end;

            // Price (from metrics_calculator)
            m.twap         = price.twap;
            m.open_price   = price.open_price;
            m.close_price  = price.close_price;
            m.high_price   = price.high_price;
            m.low_price    = price.low_price;
            m.median_price = price.median_price;
            m.log_return   = price.log_return;
            m.price_range  = price.price_range;
            m.num_swaps    = price.num_swaps;

            // Volume (from metrics_calculator)
            m.total_volume_token0 = volume.total_volume_token0;
            m.total_volume_token1 = volume.total_volume_token1;
            m.buy_volume_token0   = volume.buy_volume_token0;
            m.sell_volume_token0  = volume.sell_volume_token0;
            m.buy_volume_token1   = volume.buy_volume_token1;
            m.sell_volume_token1  = volume.sell_volume_token1;

            // Liquidity accounting (raw bookkeeping)
            accumulate_liquidity_metrics(m, window_liq);

            // Pool state snapshot
            m.current_tick         = snap.current_tick;
            m.current_price        = snap.current_price;
            m.total_open_positions = snap.total_open_positions;
            m.in_range_positions   = snap.in_range_positions;

            // Engineered features — RL state inputs
            m.rolling_volatility    = features.rolling_volatility;
            m.trade_flow_imbalance  = features.trade_flow_imbalance;
            m.liquidity_utilisation = features.liquidity_utilisation;
            m.impermanent_loss      = features.impermanent_loss;

            windows.push_back(m);
            window_start = window_end;
        }

        pool_windows[pool_id] = move(windows);
        cout << "    Created " << pool_windows[pool_id].size() << " windows\n";
    }

    return pool_windows;
}

} // namespace aggregator