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

} // namespace aggregator