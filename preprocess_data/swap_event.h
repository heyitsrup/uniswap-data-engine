#ifndef SWAPEVENT_H
#define SWAPEVENT_H

#include <string>
#include <cstdint>
using namespace std;

struct SwapEvent {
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
    double amount0_in;
    double amount0_out;
    double amount1_in;
    double amount1_out;
    string pool_id;
};

#endif

