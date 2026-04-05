#pragma once

#include <string>
#include <vector>
#include "swap_event.h"
#include "liquidity_event.h"

namespace ingestion {

struct LoadResult {
    std::vector<SwapEvent>      swaps;
    std::vector<LiquidityEvent> liquidity_events;
    int duplicates_removed_swaps;
    int duplicates_removed_liquidity;
    int malformed_rows_swaps;
    int malformed_rows_liquidity;
};

std::vector<SwapEvent> load_swaps(const std::string& filename,
                                  int& out_duplicates_removed,
                                  int& out_malformed_rows);

std::vector<LiquidityEvent> load_liquidity_events(const std::string& filename,
                                                   int& out_duplicates_removed,
                                                   int& out_malformed_rows);

LoadResult load_all(const std::string& swaps_file,
                    const std::string& liquidity_file);

}