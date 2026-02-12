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
    string pool_id;
};

#endif

