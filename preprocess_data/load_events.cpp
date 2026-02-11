#include <vector>
#include <iostream>
#include <fstream>
#include "swap_event.h"
#include "liquidity_event.h"
#include "util_functions.cpp"

vector<SwapEvent> load_swaps(const string& filename) {
    vector<SwapEvent> swaps;
    swaps.reserve(2000);
    
    ifstream file(filename);
    
    if (!file.is_open()) {
        cerr << "Error: Cannot open swaps file: " << filename << endl;
        return swaps;
    }
    
    string line;
    getline(file, line);  // Skip header
    
    int line_num = 1;
    while (getline(file, line)) {
        line_num++;
        if (line.empty()) continue;
        
        auto fields = split_csv_line(line);
        
        // YOUR CSV HAS 11 FIELDS, NOT 16!
        if (fields.size() != 11) {
            cerr << "Bad swap row at line " << line_num
                << " (fields=" << fields.size() << ", expected 11)" << endl;
            continue;
        }
        
        SwapEvent swap;
        swap.timestamp = parse_timestamp(fields[0]);
        swap.block_number = parse_int64(fields[1]);
        swap.transaction_hash = fields[2];
        swap.log_index = parse_int64(fields[3]);
        swap.event_type = fields[4];
        swap.event_display_type = fields[5];
        swap.maker = fields[6];
        swap.token0_address = fields[7];
        swap.token1_address = fields[8];
        swap.amount0 = safe_stod(fields[9]);
        swap.amount1 = safe_stod(fields[10]);
        
        // These fields don't exist in your CSV - set to zero
        swap.amount0_in = 0.0;
        swap.amount0_out = 0.0;
        swap.amount1_in = 0.0;
        swap.amount1_out = 0.0;
        
        swap.pool_id = create_pool_id(swap.token0_address, swap.token1_address);
        
        swaps.push_back(swap);
    }
    
    file.close();
    cout << "Loaded " << swaps.size() << " swap events from " << filename << endl;
    return swaps;
}

vector<LiquidityEvent> load_liquidity_events(const string& filename) {
    vector<LiquidityEvent> events;
    events.reserve(2000);
    
    ifstream file(filename);
    
    if (!file.is_open()) {
        cerr << "Error: Cannot open liquidity file: " << filename << endl;
        return events;
    }
    
    string line;
    getline(file, line);  // Skip header
    
    int line_num = 1;
    while (getline(file, line)) {
        line_num++;
        if (line.empty()) continue;
        
        auto fields = split_csv_line(line);
        
        // Liquidity CSV should have 15 fields
        if (fields.size() != 15) {
            cerr << "Bad liquidity row at line " << line_num
                << " (fields=" << fields.size() << ", expected 15)" << endl;
            continue;
        }
        
        LiquidityEvent event;
        event.timestamp = parse_timestamp(fields[0]);
        event.block_number = parse_int64(fields[1]);
        event.transaction_hash = fields[2];
        event.log_index = parse_int64(fields[3]);
        event.event_type = fields[4];
        event.event_display_type = fields[5];
        event.maker = fields[6];
        event.token0_address = fields[7];
        event.token1_address = fields[8];
        event.amount0 = safe_stod(fields[9]);
        event.amount1 = safe_stod(fields[10]);
        event.amount0_shifted = safe_stod(fields[11]);
        event.amount1_shifted = safe_stod(fields[12]);
        event.tick_lower = parse_int64(fields[13]);
        event.tick_upper = parse_int64(fields[14]);
        event.pool_id = create_pool_id(event.token0_address, event.token1_address);
        
        events.push_back(event);
    }
    
    file.close();
    cout << "Loaded " << events.size() << " liquidity events from " << filename << endl;
    return events;
}