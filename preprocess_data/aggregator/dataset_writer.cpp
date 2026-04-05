#include <iostream>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>
#include <map>
#include <set>
#include <algorithm>
#include <iomanip>

#include "pool_metrics.h"

using namespace std;

void write_aggregated_csv(const map<string, vector<PoolMetrics>> &pool_windows,
                          const string &output_file)
{
    ofstream file(output_file);

    if (!file.is_open())
    {
        cerr << "Error: Cannot create output file: " << output_file << endl;
        return;
    }

    file << "pool_id,window_start,window_end,"
         << "total_volume_token0,total_volume_token1,"
         << "volume_in_token0,volume_out_token0,"
         << "volume_in_token1,volume_out_token1,num_swaps,"
         << "net_liquidity_token0,net_liquidity_token1,"
         << "total_liquidity_added_token0,total_liquidity_removed_token0,"
         << "total_liquidity_added_token1,total_liquidity_removed_token1,"
         << "num_liquidity_events,num_mints,num_burns,"
         << "open_price,close_price,high_price,low_price,"
         << "mean_price,median_price,"
         << "price_volatility,log_returns,price_range,"
         << "min_tick_lower,max_tick_upper,tick_range_avg\n";

    for (const auto &pool_pair : pool_windows)
    {
        for (const auto &metrics : pool_pair.second)
        {
            file << fixed << setprecision(18);
            file << metrics.pool_id << ","
                 << metrics.window_start << ","
                 << metrics.window_end << ","
                 << metrics.total_volume_token0 << ","
                 << metrics.total_volume_token1 << ","
                 << metrics.volume_in_token0 << ","
                 << metrics.volume_out_token0 << ","
                 << metrics.volume_in_token1 << ","
                 << metrics.volume_out_token1 << ","
                 << metrics.num_swaps << ","
                 << metrics.net_liquidity_token0 << ","
                 << metrics.net_liquidity_token1 << ","
                 << metrics.total_liquidity_added_token0 << ","
                 << metrics.total_liquidity_removed_token0 << ","
                 << metrics.total_liquidity_added_token1 << ","
                 << metrics.total_liquidity_removed_token1 << ","
                 << metrics.num_liquidity_events << ","
                 << metrics.num_mints << ","
                 << metrics.num_burns << ","
                 << metrics.open_price << ","
                 << metrics.close_price << ","
                 << metrics.high_price << ","
                 << metrics.low_price << ","
                 << metrics.mean_price << ","
                 << metrics.median_price << ","
                 << metrics.price_volatility << ","
                 << metrics.log_returns << ","
                 << metrics.price_range << ","
                 << metrics.min_tick_lower << ","
                 << metrics.max_tick_upper << ","
                 << metrics.tick_range_avg << "\n";
        }
    }

    file.close();
    cout << "\nWrote aggregated metrics to: " << output_file << endl;
}

void write_pool_summary(const map<string, vector<PoolMetrics>> &pool_windows,
                        const string &output_file)
{
    ofstream file(output_file);

    if (!file.is_open())
    {
        cerr << "Error: Cannot create output file: " << output_file << endl;
        return;
    }

    file << "pool_id,num_windows,total_swaps,total_volume_token0,total_volume_token1,"
         << "total_liquidity_added_token0,total_liquidity_added_token1,"
         << "avg_price_volatility,avg_log_returns\n";

    for (const auto &pool_pair : pool_windows)
    {
        const string &pool_id = pool_pair.first;
        const vector<PoolMetrics> &windows = pool_pair.second;

        int total_swaps = 0;
        double total_vol0 = 0.0, total_vol1 = 0.0;
        double total_liq_added0 = 0.0, total_liq_added1 = 0.0;
        double sum_volatility = 0.0, sum_returns = 0.0;
        int vol_count = 0, returns_count = 0;

        for (const auto &w : windows)
        {
            total_swaps += w.num_swaps;
            total_vol0 += w.total_volume_token0;
            total_vol1 += w.total_volume_token1;
            total_liq_added0 += w.total_liquidity_added_token0;
            total_liq_added1 += w.total_liquidity_added_token1;

            if (w.price_volatility > 0)
            {
                sum_volatility += w.price_volatility;
                vol_count++;
            }
            if (w.log_returns != 0)
            {
                sum_returns += w.log_returns;
                returns_count++;
            }
        }

        double avg_vol = (vol_count > 0) ? sum_volatility / vol_count : 0.0;
        double avg_returns = (returns_count > 0) ? sum_returns / returns_count : 0.0;

        file << fixed << setprecision(18);
        file << pool_id << ","
             << windows.size() << ","
             << total_swaps << ","
             << total_vol0 << ","
             << total_vol1 << ","
             << total_liq_added0 << ","
             << total_liq_added1 << ","
             << avg_vol << ","
             << avg_returns << "\n";
    }

    file.close();
    cout << "Wrote pool summary to: " << output_file << endl;
}