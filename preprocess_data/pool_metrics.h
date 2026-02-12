#ifndef POOLMETRICS_H
#define POOLMETRICS_H

#include <string>
#include <cstdint>
using namespace std;

struct PoolMetrics {
    string pool_id;
    uint64_t window_start;
    uint64_t window_end;
    
    // Trading metrics
    double total_volume_token0;
    double total_volume_token1;
    double volume_in_token0;
    double volume_out_token0;
    double volume_in_token1;
    double volume_out_token1;
    int num_swaps;
    
    // Liquidity metrics
    double net_liquidity_token0;
    double net_liquidity_token1;
    double total_liquidity_added_token0;
    double total_liquidity_removed_token0;
    double total_liquidity_added_token1;
    double total_liquidity_removed_token1;
    int num_liquidity_events;
    int num_mints;
    int num_burns;
    
    // Price metrics
    double open_price;
    double close_price;
    double high_price;
    double low_price;
    double mean_price;
    double median_price;
    
    // Volatility metrics
    double price_volatility;
    double log_returns;
    double price_range;
    
    // Tick range metrics
    int64_t min_tick_lower;
    int64_t max_tick_upper;
    double tick_range_avg;
};

#endif