#ifndef LIQUIDITYEVENT_H
#define LIQUIDITYEVENT_H

#include <string>
#include <cstdint>
using namespace std;

struct LiquidityEvent {
    uint64_t timestamp;
    uint64_t block_number;
    string transaction_hash;
    uint64_t log_index;
    string event_type;
    string event_display_type;
    string maker;
    string token0_address;
    string token1_address;
    double amount0;
    double amount1;
    double amount0_shifted;
    double amount1_shifted;
    int64_t tick_lower;
    int64_t tick_upper;
    string pool_id;
};

#endif