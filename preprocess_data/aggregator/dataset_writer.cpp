#include "dataset_writer.h"

#include <iostream>
#include <fstream>
#include <iomanip>
#include <cmath>

using namespace std;

namespace aggregator {

// ============================================================================
// WRITE AGGREGATED METRICS — one row per pool per window
// ============================================================================

bool write_aggregated_csv(
    const map<string, vector<PoolMetrics>>& pool_windows,
    const string& output_file)
{
    ofstream file(output_file);
    if (!file.is_open()) {
        cerr << "[writer] Error: Cannot create output file: " << output_file << "\n";
        return false;
    }

    // -----------------------------------------------------------------------
    // HEADER
    // Column groups match PoolMetrics struct layout. Engineered features are
    // last so Python can do:  state = row[-4:]  to get the RL state vector.
    // -----------------------------------------------------------------------
    file << "pool_id,window_start,window_end,"

         // Price metrics
         << "twap,open_price,close_price,high_price,low_price,"
         << "median_price,log_return,price_range,num_swaps,"

         // Volume metrics
         << "total_volume_token0,total_volume_token1,"
         << "buy_volume_token0,sell_volume_token0,"
         << "buy_volume_token1,sell_volume_token1,"

         // Liquidity accounting
         << "net_liquidity_token0,net_liquidity_token1,"
         << "total_liquidity_added_token0,total_liquidity_removed_token0,"
         << "total_liquidity_added_token1,total_liquidity_removed_token1,"
         << "num_liquidity_events,num_mints,num_burns,tick_range_avg,"

         // Pool state snapshot
         << "current_tick,current_price,"
         << "total_open_positions,in_range_positions,"

         // Engineered features (RL state vector)
         << "rolling_volatility,trade_flow_imbalance,"
         << "liquidity_utilisation,impermanent_loss"
         << "\n";

    // -----------------------------------------------------------------------
    // ROWS
    // -----------------------------------------------------------------------
    file << fixed << setprecision(18);

    int total_rows = 0;

    for (const auto& [pool_id, windows] : pool_windows) {
        for (const auto& m : windows) {

            file << m.pool_id        << ","
                 << m.window_start   << ","
                 << m.window_end     << ","

                 // Price
                 << m.twap           << ","
                 << m.open_price     << ","
                 << m.close_price    << ","
                 << m.high_price     << ","
                 << m.low_price      << ","
                 << m.median_price   << ","
                 << m.log_return     << ","
                 << m.price_range    << ","
                 << m.num_swaps      << ","

                 // Volume
                 << m.total_volume_token0 << ","
                 << m.total_volume_token1 << ","
                 << m.buy_volume_token0   << ","
                 << m.sell_volume_token0  << ","
                 << m.buy_volume_token1   << ","
                 << m.sell_volume_token1  << ","

                 // Liquidity
                 << m.net_liquidity_token0            << ","
                 << m.net_liquidity_token1            << ","
                 << m.total_liquidity_added_token0    << ","
                 << m.total_liquidity_removed_token0  << ","
                 << m.total_liquidity_added_token1    << ","
                 << m.total_liquidity_removed_token1  << ","
                 << m.num_liquidity_events            << ","
                 << m.num_mints                       << ","
                 << m.num_burns                       << ","
                 << m.tick_range_avg                  << ","

                 // Pool state
                 << m.current_tick          << ","
                 << m.current_price         << ","
                 << m.total_open_positions  << ","
                 << m.in_range_positions    << ","

                 // Engineered features
                 << m.rolling_volatility    << ","
                 << m.trade_flow_imbalance  << ","
                 << m.liquidity_utilisation << ","
                 << m.impermanent_loss
                 << "\n";

            total_rows++;
        }
    }

    file.close();
    cout << "[writer] Wrote " << total_rows << " rows to: " << output_file << "\n";
    return true;
}

// ============================================================================
// WRITE POOL SUMMARY — one row per pool
// ============================================================================

bool write_pool_summary(
    const map<string, vector<PoolMetrics>>& pool_windows,
    const string& output_file)
{
    ofstream file(output_file);
    if (!file.is_open()) {
        cerr << "[writer] Error: Cannot create output file: " << output_file << "\n";
        return false;
    }

    file << "pool_id,num_windows,total_swaps,"
         << "total_volume_token0,total_volume_token1,"
         << "total_liquidity_added_token0,total_liquidity_added_token1,"
         // Rolling volatility: report the final window value (the most
         // informed estimate, having seen the full trailing history)
         // and the mean across all windows for completeness.
         << "final_rolling_volatility,mean_rolling_volatility,"
         << "mean_trade_flow_imbalance,"
         << "mean_liquidity_utilisation,"
         << "mean_impermanent_loss,"
         << "total_open_positions_final\n";

    file << fixed << setprecision(18);

    for (const auto& [pool_id, windows] : pool_windows) {
        if (windows.empty()) continue;

        int    total_swaps    = 0;
        double total_vol0     = 0.0, total_vol1     = 0.0;
        double total_liq_add0 = 0.0, total_liq_add1 = 0.0;

        // Feature accumulators — only count windows that had swap data
        double sum_rolling_vol   = 0.0;
        double sum_imbalance     = 0.0;
        double sum_utilisation   = 0.0;
        double sum_il            = 0.0;
        int    feature_count     = 0;   // Windows with at least one swap

        for (const auto& w : windows) {
            total_swaps    += w.num_swaps;
            total_vol0     += w.total_volume_token0;
            total_vol1     += w.total_volume_token1;
            total_liq_add0 += w.total_liquidity_added_token0;
            total_liq_add1 += w.total_liquidity_added_token1;

            // Only include windows with activity in feature averages —
            // empty windows have zero-valued features that would bias means.
            if (w.num_swaps > 0) {
                sum_rolling_vol += w.rolling_volatility;
                sum_imbalance   += w.trade_flow_imbalance;
                sum_utilisation += w.liquidity_utilisation;
                sum_il          += w.impermanent_loss;
                feature_count++;
            }
        }

        double mean_vol  = (feature_count > 0) ? sum_rolling_vol / feature_count : 0.0;
        double mean_imb  = (feature_count > 0) ? sum_imbalance   / feature_count : 0.0;
        double mean_util = (feature_count > 0) ? sum_utilisation / feature_count : 0.0;
        double mean_il   = (feature_count > 0) ? sum_il          / feature_count : 0.0;

        // Final window values — most informed rolling estimates
        const PoolMetrics& last = windows.back();

        file << pool_id                         << ","
             << windows.size()                  << ","
             << total_swaps                     << ","
             << total_vol0                      << ","
             << total_vol1                      << ","
             << total_liq_add0                  << ","
             << total_liq_add1                  << ","
             << last.rolling_volatility         << ","  // final window value
             << mean_vol                        << ","  // cross-window mean
             << mean_imb                        << ","
             << mean_util                       << ","
             << mean_il                         << ","
             << last.total_open_positions       << "\n";
    }

    file.close();
    cout << "[writer] Wrote pool summary to: " << output_file << "\n";
    return true;
}

} // namespace aggregator