#include <iostream>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>
#include <map>
#include <set>
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <limits>
#include <cstdint>

#include "swap_event.h" 
#include "liquidity_event.h"
#include "pool_metrics.h"

using namespace std;

// ============================================================================
<<<<<<< HEAD:preprocess_data/uniswap_preprocess.cpp
// DATA STRUCTURES
// ============================================================================

struct SwapEvent
{
    uint64_t timestamp;                // Unix timestamp of the swap event
    uint64_t block_number;             // Block number in which the swap occurred
    string transaction_hash;           // Hash of the transaction containing the swap
    uint64_t log_index;                // Log index of the swap event within the transaction
    string event_type;                 // Type of the event (e.g., "swap")
    string event_display_type;         // Display type for the event (e.g., "Swap")
    string maker;                      // Address of the swap initiator (the "maker" of the swap)
    string token0_address;             // Address of token0 in the pool (e.g., WETH)
    string token1_address;             // Address of token1 in the pool (e.g., USDT)
    double amount0;                    // Amount of token0 involved in the swap (positive for token0 received by the pool, negative for token0 sent out)
    double amount1;                    // Amount of token1 involved in the swap (positive for token1 received by the pool, negative for token1 sent out)
    double amount0_in;                 // Amount of token0 sent into the pool (positive value, 0 if token0 is not input)
    double amount0_out;                // Amount of token0 sent out from the pool (positive value, 0 if token0 is not output)
    double amount1_in;                 // Amount of token1 sent into the pool (positive value, 0 if token1 is not input)
    double amount1_out;                // Amount of token1 sent out from the pool (positive value, 0 if token1 is not output)
    double amount_non_liquidity_token; // Amount of the non-liquidity token involved in the swap (positive for amount received by the pool, negative for amount sent out)
    string pool_id;                    // The unique identifier for the Uniswap V3 pool; {token0_address}_{token1_address} format
};

struct LiquidityEvent
{
    uint64_t timestamp;        // Unix timestamp of the liquidity event
    uint64_t block_number;     // Block number in which the liquidity event occurred
    string transaction_hash;   // Hash of the transaction containing the liquidity event
    uint64_t log_index;        // Log index of the liquidity event within the transaction
    string event_type;         // Type of the event (e.g., "mint" or "burn")
    string event_display_type; // Display type for the event (e.g., "Mint" or "Burn")
    string maker;              // Address of the liquidity provider (the "maker" of the liquidity event)
    string token0_address;     // Address of token0 in the pool (e.g., WETH)
    string token1_address;     // Address of token1 in the pool (e.g., USDT)
    double amount0;            // Amount of token0 involved in the liquidity event (positive for mints, negative for burns)
    double amount1;            // Amount of token1 involved in the liquidity event (positive for mints, negative for burns)
    double amount0_shifted;    // Amount of token0 shifted in the liquidity event (positive for mints, negative for burns, 0 if no shift)
    double amount1_shifted;    // Amount of token1 shifted in the liquidity event (positive for mints, negative for burns, 0 if no shift)
    int64_t tick_lower;        // Lower tick of the liquidity position (for mints) or the position being removed (for burns)
    int64_t tick_upper;        // Upper tick of the liquidity position (for mints) or the position being removed (for burns)
    string pool_id;            // The unique identifier for the Uniswap V3 pool; {token0_address}_{token1_address} format
};

struct PoolMetrics
{
    string pool_id;        // The unique identifier for the Uniswap V3 pool; {token0_address}_{token1_address} format
    uint64_t window_start; // Unix timestamp marking the beginning of this time window
    uint64_t window_end;   // Unix timestamp marking the end of this time window

    // Trading metrics
    double total_volume_token0; // Total amount of token0 (WETH) traded during this window
    double total_volume_token1; // Total amount of token1 (USDT) traded during this window
    double volume_in_token0;    // Total amount of token0 received by the pool (swaps where token0 is input)
    double volume_out_token0;   // Total amount of token0 sent out by the pool (swaps where token0 is output)
    double volume_in_token1;    // Total amount of token1 received by the pool (swaps where token1 is input)
    double volume_out_token1;   // Total amount of token1 sent out by the pool (swaps where token1 is output)
    int num_swaps;              // Total number of swap events in this window

    // Liquidity metrics
    double net_liquidity_token0;           // Net change in token0 liquidity (total added - total removed) during this window
    double net_liquidity_token1;           // Net change in token1 liquidity (total added - total removed) during this window
    double total_liquidity_added_token0;   // Total amount of token0 added to the pool (sum of all mints) during this window
    double total_liquidity_removed_token0; // Total amount of token0 removed from the pool (sum of all burns) during this window
    double total_liquidity_added_token1;   // Total amount of token1 added to the pool (sum of all mints) during this window
    double total_liquidity_removed_token1; // Total amount of token1 removed from the pool (sum of all burns) during this window
    int num_liquidity_events;              // Total number of liquidity events (mints + burns) in this window
    int num_mints;                         // Total number of mint events in this window
    int num_burns;                         // Total number of burn events in this window

    // Price metrics
    double open_price;   // Price at the beginning of the window (price of token1 in terms of token0)
    double close_price;  // Price at the end of the window (price of token1 in terms of token0)
    double high_price;   // Highest price during the window (price of token1 in terms of token0)
    double low_price;    // Lowest price during the window (price of token1 in terms of token0)
    double mean_price;   // Average price during the window (price of token1 in terms of token0)
    double median_price; // Median price during the window (price of token1 in terms of token0)

    // Volatility metrics
    double price_volatility; // Standard deviation of log returns during the window
    double log_returns;      // Log return from open to close price during the window
    double price_range;      // Difference between high and low price during the window

    // Tick range metrics
    int64_t min_tick_lower; // Minimum tick_lower observed in liquidity events during this window
    int64_t max_tick_upper; // Maximum tick_upper observed in liquidity events during this window
    double tick_range_avg;  // Average tick range (tick_upper - tick_lower) observed in liquidity events during this window
};

// ============================================================================
// UTILITY FUNCTIONS
// ============================================================================

uint64_t parse_timestamp(const string &ts_str)
{
    try
    {
=======
// UTILITY FUNCTIONS
// ============================================================================

#include <cstdint>
#include <vector>
#include <iostream>
#include <cmath>
#include <string>
#include <sstream>

using namespace std;

uint64_t parse_timestamp(const string& ts_str) {
    if (ts_str.empty()) return 0;
    try {
>>>>>>> 63ee7ed816b39d13986d84ec473bb891545b53d0:preprocess_data/preprocess_data.cpp
        return stoull(ts_str);
    }
    catch (...)
    {
        return 0;
    }
}

int64_t parse_int64(const string &s)
{
    if (s.empty())
        return 0;
    try
    {
        return stoll(s);
    }
    catch (...)
    {
        return 0;
    }
}

double safe_stod(const string &s)
{
    if (s.empty())
        return 0.0;

<<<<<<< HEAD:preprocess_data/uniswap_preprocess.cpp
    char *end = nullptr;
    double v = strtod(s.c_str(), &end);

    if (end == s.c_str())
        return 0.0; // no parse
    if (!isfinite(v))
        return 0.0; // NaN / inf guard

    return v;
}

string trim(const string &str)
{
    size_t first = str.find_first_not_of(" \t\r\n\"");
    if (first == string::npos)
        return "";
=======
    try {
        double v = stod(s);
        if (!isfinite(v)) return 0.0;
        return v;
    } catch (...) {
        return 0.0;
    }
}

string trim(const string& str) {
    if (str.empty()) return "";
    
    size_t first = str.find_first_not_of(" \t\r\n\"");
    if (first == string::npos) return "";
    
>>>>>>> 63ee7ed816b39d13986d84ec473bb891545b53d0:preprocess_data/preprocess_data.cpp
    size_t last = str.find_last_not_of(" \t\r\n\"");
    return str.substr(first, last - first + 1);
}

<<<<<<< HEAD:preprocess_data/uniswap_preprocess.cpp
vector<string> split_csv_line(const string &line)
{
    vector<string> result;
    string current;
    bool in_quotes = false;

    for (char c : line)
    {
        if (c == '"')
        {
            in_quotes = !in_quotes;
        }
        else if (c == ',' && !in_quotes)
        {
            result.push_back(trim(current));
            current.clear();
        }
        else
        {
            current += c;
        }
=======
// COMPLETELY REWRITTEN - SAFER CSV PARSER
vector<string> split_csv_line(const string& line) {
    vector<string> result;
    
    if (line.empty()) {
        return result;
>>>>>>> 63ee7ed816b39d13986d84ec473bb891545b53d0:preprocess_data/preprocess_data.cpp
    }
    
    // Use stringstream approach - much safer
    stringstream ss(line);
    string field;
    
    while (getline(ss, field, ',')) {
        result.push_back(trim(field));
    }
    
    return result;
}

<<<<<<< HEAD:preprocess_data/uniswap_preprocess.cpp
string create_pool_id(const string &token0, const string &token1)
{
    return token0 + "_" + token1;
=======
string create_pool_id(const string& token0, const string& token1) {
    // Validate inputs
    if (token0.empty() || token1.empty()) {
        return "INVALID_POOL";
    }
    
    // Create pool ID with validation
    string result;
    result.reserve(token0.length() + token1.length() + 1);
    result = token0;
    result += "_";
    result += token1;
    return result;
>>>>>>> 63ee7ed816b39d13986d84ec473bb891545b53d0:preprocess_data/preprocess_data.cpp
}

// ============================================================================
// LOADING AND PARSING
// ============================================================================

vector<SwapEvent> load_swaps(const string &filename)
{
    vector<SwapEvent> swaps;
<<<<<<< HEAD:preprocess_data/uniswap_preprocess.cpp
    ifstream file(filename);

    if (!file.is_open())
    {
        cerr << "Error: Cannot open swaps file: " << filename << endl;
        return swaps;
    }

=======
    swaps.reserve(2000);
    
    ifstream file(filename);
    
>>>>>>> 63ee7ed816b39d13986d84ec473bb891545b53d0:preprocess_data/preprocess_data.cpp
    string line;
    getline(file, line); // Skip header

    int line_num = 1;
    while (getline(file, line))
    {
        line_num++;
        if (line.empty())
            continue;

        auto fields = split_csv_line(line);
<<<<<<< HEAD:preprocess_data/uniswap_preprocess.cpp
        if (fields.size() != 16)
        {
=======
        
        if (fields.size() != 11) {
>>>>>>> 63ee7ed816b39d13986d84ec473bb891545b53d0:preprocess_data/preprocess_data.cpp
            cerr << "Bad swap row at line " << line_num
                 << " (fields=" << fields.size() << ")\n";
            continue;
        }

        SwapEvent swap;
<<<<<<< HEAD:preprocess_data/uniswap_preprocess.cpp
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
        swap.amount0_in = safe_stod(fields[11]);
        swap.amount0_out = safe_stod(fields[12]);
        swap.amount1_in = safe_stod(fields[13]);
        swap.amount1_out = safe_stod(fields[14]);
        swap.amount_non_liquidity_token = safe_stod(fields[15]);
        swap.pool_id = create_pool_id(swap.token0_address, swap.token1_address);

=======
        try {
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
            swap.pool_id = create_pool_id(swap.token0_address, swap.token1_address);
        } catch (const exception& e) {
            cerr << "Exception at line " << line_num << ": " << e.what() << endl;
            continue;
        }
        
>>>>>>> 63ee7ed816b39d13986d84ec473bb891545b53d0:preprocess_data/preprocess_data.cpp
        swaps.push_back(swap);
    }

    file.close();
    cout << "Loaded " << swaps.size() << " swap events from " << filename << endl;
    return swaps;
}

vector<LiquidityEvent> load_liquidity_events(const string &filename)
{
    vector<LiquidityEvent> events;
    ifstream file(filename);

    if (!file.is_open())
    {
        cerr << "Error: Cannot open liquidity file: " << filename << endl;
        return events;
    }

    string line;
    getline(file, line); // Skip header

    int line_num = 1;
    while (getline(file, line))
    {
        line_num++;
        if (line.empty())
            continue;

        auto fields = split_csv_line(line);
        if (fields.size() != 15)
        {
            cerr << "Bad liquidity row at line " << line_num
                 << " (fields=" << fields.size() << ")\n";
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

// ============================================================================
// METRIC COMPUTATION
// ============================================================================

double calculate_price(double amount1, double amount0)
{
    if (abs(amount0) > 1e-18)
    {
        return abs(amount1) / abs(amount0);
    }
    return 0.0;
}

double calculate_volatility(const vector<double> &prices)
{
    if (prices.size() < 2)
        return 0.0;

    vector<double> log_returns;
    for (size_t i = 1; i < prices.size(); i++)
    {
        if (prices[i - 1] > 1e-18 && prices[i] > 1e-18)
        {
            log_returns.push_back(log(prices[i] / prices[i - 1]));
        }
    }

    if (log_returns.empty())
        return 0.0;

    double mean = 0.0;
    for (double r : log_returns)
        mean += r;
    mean /= log_returns.size();

    double variance = 0.0;
    for (double r : log_returns)
    {
        variance += (r - mean) * (r - mean);
    }
    variance /= log_returns.size();

    return sqrt(variance);
}

double calculate_median(vector<double> values)
{
    if (values.empty())
        return 0.0;

    sort(values.begin(), values.end());
    size_t n = values.size();

    if (n % 2 == 0)
    {
        return (values[n / 2 - 1] + values[n / 2]) / 2.0;
    }
    else
    {
        return values[n / 2];
    }
}

map<string, vector<PoolMetrics>> aggregate_by_time_windows(
    const vector<SwapEvent> &swaps,
    const vector<LiquidityEvent> &liquidity_events,
    uint64_t window_size_seconds)
{
    if (window_size_seconds == 0)
    {
        throw runtime_error("window_size_seconds cannot be zero");
    }

    map<string, vector<PoolMetrics>> pool_windows;

    set<string> pool_ids;
    for (const auto &swap : swaps)
        pool_ids.insert(swap.pool_id);
    for (const auto &event : liquidity_events)
        pool_ids.insert(event.pool_id);

    cout << "\nProcessing " << pool_ids.size() << " unique pools..." << endl;

    for (const string &pool_id : pool_ids)
    {
        cout << "  Processing pool: " << pool_id << "..." << endl;

        vector<SwapEvent> pool_swaps;
        vector<LiquidityEvent> pool_liq_events;
<<<<<<< HEAD:preprocess_data/uniswap_preprocess.cpp

        for (const auto &swap : swaps)
        {
            if (swap.pool_id == pool_id)
                pool_swaps.push_back(swap);
=======
        
        // Filter events for this pool
        for (const auto& swap : swaps) {
            if (swap.pool_id == pool_id) pool_swaps.push_back(swap);
>>>>>>> 63ee7ed816b39d13986d84ec473bb891545b53d0:preprocess_data/preprocess_data.cpp
        }
        for (const auto &event : liquidity_events)
        {
            if (event.pool_id == pool_id)
                pool_liq_events.push_back(event);
        }
<<<<<<< HEAD:preprocess_data/uniswap_preprocess.cpp

        if (pool_swaps.empty() && pool_liq_events.empty())
            continue;

        sort(pool_swaps.begin(), pool_swaps.end(),
             [](const SwapEvent &a, const SwapEvent &b)
             { return a.timestamp < b.timestamp; });
        sort(pool_liq_events.begin(), pool_liq_events.end(),
             [](const LiquidityEvent &a, const LiquidityEvent &b)
             { return a.timestamp < b.timestamp; });

        uint64_t min_time = UINT64_MAX;
        uint64_t max_time = 0;

        for (const auto &swap : pool_swaps)
        {
            min_time = min(min_time, swap.timestamp);
            max_time = max(max_time, swap.timestamp);
        }
        for (const auto &event : pool_liq_events)
        {
            min_time = min(min_time, event.timestamp);
            max_time = max(max_time, event.timestamp);
        }

        vector<PoolMetrics> windows;
        uint64_t current_window_start = min_time;

        while (current_window_start <= max_time)
        {
=======
        
        if (pool_swaps.empty() && pool_liq_events.empty()) {
            cout << "    Warning: No events for pool " << pool_id << ", skipping" << endl;
            continue;
        }
        
        // Sort by timestamp
        sort(pool_swaps.begin(), pool_swaps.end(), 
             [](const SwapEvent& a, const SwapEvent& b) { return a.timestamp < b.timestamp; });
        sort(pool_liq_events.begin(), pool_liq_events.end(), 
             [](const LiquidityEvent& a, const LiquidityEvent& b) { return a.timestamp < b.timestamp; });
        
        // Find time range
        uint64_t min_time = UINT64_MAX;
        uint64_t max_time = 0;
        
        for (const auto& swap : pool_swaps) {
            if (swap.timestamp > 0) {  // Skip zero timestamps
                min_time = min(min_time, swap.timestamp);
                max_time = max(max_time, swap.timestamp);
            }
        }
        for (const auto& event : pool_liq_events) {
            if (event.timestamp > 0) {  // Skip zero timestamps
                min_time = min(min_time, event.timestamp);
                max_time = max(max_time, event.timestamp);
            }
        }
        
        // Validate time range
        if (min_time == UINT64_MAX || max_time == 0) {
            cerr << "    Error: Invalid timestamps for pool " << pool_id << ", skipping" << endl;
            continue;
        }
        
        if (max_time < min_time) {
            cerr << "    Error: max_time < min_time for pool " << pool_id << ", skipping" << endl;
            continue;
        }
        
        // Safety check: prevent creating too many windows
        uint64_t time_span = max_time - min_time;
        uint64_t estimated_windows = (time_span / window_size_seconds) + 1;
        
        const uint64_t MAX_WINDOWS = 100000;  // Safety limit
        if (estimated_windows > MAX_WINDOWS) {
            cerr << "    Error: Would create " << estimated_windows << " windows for pool " 
                 << pool_id << " (max allowed: " << MAX_WINDOWS << ")" << endl;
            cerr << "    Time span: " << time_span << " seconds, Window size: " 
                 << window_size_seconds << " seconds" << endl;
            cerr << "    Consider using a larger window size" << endl;
            continue;
        }
        
        cout << "    Time range: " << min_time << " to " << max_time 
             << " (" << time_span << " seconds)" << endl;
        cout << "    Estimated windows: " << estimated_windows << endl;
        
        // Create time windows
        vector<PoolMetrics> windows;
        windows.reserve(estimated_windows);  // Pre-allocate memory
        
        uint64_t current_window_start = min_time;
        uint64_t iteration_count = 0;
        const uint64_t MAX_ITERATIONS = MAX_WINDOWS + 1;  // Extra safety check
        
        while (current_window_start <= max_time && iteration_count < MAX_ITERATIONS) {
            iteration_count++;
            
>>>>>>> 63ee7ed816b39d13986d84ec473bb891545b53d0:preprocess_data/preprocess_data.cpp
            uint64_t window_end = current_window_start + window_size_seconds;

            PoolMetrics metrics;
            metrics.pool_id = pool_id;
            metrics.window_start = current_window_start;
            metrics.window_end = window_end;
<<<<<<< HEAD:preprocess_data/uniswap_preprocess.cpp

=======
            
            // Initialize all metrics to zero
>>>>>>> 63ee7ed816b39d13986d84ec473bb891545b53d0:preprocess_data/preprocess_data.cpp
            metrics.total_volume_token0 = 0.0;
            metrics.total_volume_token1 = 0.0;
            metrics.volume_in_token0 = 0.0;
            metrics.volume_out_token0 = 0.0;
            metrics.volume_in_token1 = 0.0;
            metrics.volume_out_token1 = 0.0;
            metrics.num_swaps = 0;

            metrics.net_liquidity_token0 = 0.0;
            metrics.net_liquidity_token1 = 0.0;
            metrics.total_liquidity_added_token0 = 0.0;
            metrics.total_liquidity_removed_token0 = 0.0;
            metrics.total_liquidity_added_token1 = 0.0;
            metrics.total_liquidity_removed_token1 = 0.0;
            metrics.num_liquidity_events = 0;
            metrics.num_mints = 0;
            metrics.num_burns = 0;

            metrics.open_price = 0.0;
            metrics.close_price = 0.0;
            metrics.high_price = 0.0;
            metrics.low_price = numeric_limits<double>::max();
            metrics.mean_price = 0.0;
            metrics.median_price = 0.0;

            metrics.price_volatility = 0.0;
            metrics.log_returns = 0.0;
            metrics.price_range = 0.0;

            metrics.min_tick_lower = numeric_limits<int64_t>::max();
            metrics.max_tick_upper = numeric_limits<int64_t>::min();
            metrics.tick_range_avg = 0.0;

            vector<double> prices;
            vector<int64_t> tick_ranges;
<<<<<<< HEAD:preprocess_data/uniswap_preprocess.cpp

            for (const auto &swap : pool_swaps)
            {
                if (swap.timestamp >= current_window_start && swap.timestamp < window_end)
                {
                    metrics.num_swaps++;
                    metrics.total_volume_token0 += abs(swap.amount0);
                    metrics.total_volume_token1 += abs(swap.amount1);
                    metrics.volume_in_token0 += swap.amount0_in;
                    metrics.volume_out_token0 += swap.amount0_out;
                    metrics.volume_in_token1 += swap.amount1_in;
                    metrics.volume_out_token1 += swap.amount1_out;

                    double price = calculate_price(swap.amount1, swap.amount0);
                    if (price > 0)
                    {
=======
            
            // Process swaps in this window
            for (const auto& swap : pool_swaps) {
                if (swap.timestamp >= current_window_start && swap.timestamp < window_end) {
                    metrics.num_swaps++;
                    metrics.total_volume_token0 += abs(swap.amount0);
                    metrics.total_volume_token1 += abs(swap.amount1);
                    
                    double price = calculate_price(swap.amount1, swap.amount0);
                    if (price > 0 && isfinite(price)) {  // Validate price
>>>>>>> 63ee7ed816b39d13986d84ec473bb891545b53d0:preprocess_data/preprocess_data.cpp
                        prices.push_back(price);

                        if (metrics.open_price == 0.0)
                        {
                            metrics.open_price = price;
                        }
                        metrics.close_price = price;
                        metrics.high_price = max(metrics.high_price, price);
                        metrics.low_price = min(metrics.low_price, price);
                    }
                }
            }
<<<<<<< HEAD:preprocess_data/uniswap_preprocess.cpp

            for (const auto &event : pool_liq_events)
            {
                if (event.timestamp >= current_window_start && event.timestamp < window_end)
                {
=======
            
            // Process liquidity events in this window
            for (const auto& event : pool_liq_events) {
                if (event.timestamp >= current_window_start && event.timestamp < window_end) {
>>>>>>> 63ee7ed816b39d13986d84ec473bb891545b53d0:preprocess_data/preprocess_data.cpp
                    metrics.num_liquidity_events++;

                    if (event.event_type == "mint" || event.event_display_type == "Mint")
                    {
                        metrics.num_mints++;
                        metrics.net_liquidity_token0 += event.amount0;
                        metrics.net_liquidity_token1 += event.amount1;
                        metrics.total_liquidity_added_token0 += abs(event.amount0);
                        metrics.total_liquidity_added_token1 += abs(event.amount1);
                    }
                    else if (event.event_type == "burn" || event.event_display_type == "Burn")
                    {
                        metrics.num_burns++;
                        metrics.net_liquidity_token0 -= abs(event.amount0);
                        metrics.net_liquidity_token1 -= abs(event.amount1);
                        metrics.total_liquidity_removed_token0 += abs(event.amount0);
                        metrics.total_liquidity_removed_token1 += abs(event.amount1);
                    }

                    metrics.min_tick_lower = min(metrics.min_tick_lower, event.tick_lower);
                    metrics.max_tick_upper = max(metrics.max_tick_upper, event.tick_upper);
                    
                    int64_t tick_range = event.tick_upper - event.tick_lower;
                    if (tick_range >= 0) {  // Validate tick range
                        tick_ranges.push_back(tick_range);
                    }
                }
            }
<<<<<<< HEAD:preprocess_data/uniswap_preprocess.cpp

            if (!prices.empty())
            {
                double sum_prices = 0.0;
                for (double p : prices)
                    sum_prices += p;
=======
            
            // Calculate derived price metrics
            if (!prices.empty()) {
                double sum_prices = 0.0;
                for (double p : prices) {
                    if (isfinite(p)) sum_prices += p;
                }
>>>>>>> 63ee7ed816b39d13986d84ec473bb891545b53d0:preprocess_data/preprocess_data.cpp
                metrics.mean_price = sum_prices / prices.size();

                metrics.median_price = calculate_median(prices);
                metrics.price_volatility = calculate_volatility(prices);
<<<<<<< HEAD:preprocess_data/uniswap_preprocess.cpp

                if (metrics.open_price > 1e-18)
                {
                    metrics.log_returns = log(metrics.close_price / metrics.open_price);
=======
                
                if (metrics.open_price > 1e-18 && metrics.close_price > 0) {
                    double log_return = log(metrics.close_price / metrics.open_price);
                    if (isfinite(log_return)) {
                        metrics.log_returns = log_return;
                    }
>>>>>>> 63ee7ed816b39d13986d84ec473bb891545b53d0:preprocess_data/preprocess_data.cpp
                }

                metrics.price_range = metrics.high_price - metrics.low_price;
<<<<<<< HEAD:preprocess_data/uniswap_preprocess.cpp
            }
            else
            {
                metrics.low_price = 0.0;
            }

            if (!tick_ranges.empty())
            {
=======
            } else {
                metrics.low_price = 0.0;  // Reset if no prices
            }
            
            // Calculate average tick range
            if (!tick_ranges.empty()) {
>>>>>>> 63ee7ed816b39d13986d84ec473bb891545b53d0:preprocess_data/preprocess_data.cpp
                double sum_ranges = 0.0;
                for (int64_t r : tick_ranges)
                    sum_ranges += r;
                metrics.tick_range_avg = sum_ranges / tick_ranges.size();
            }
<<<<<<< HEAD:preprocess_data/uniswap_preprocess.cpp

            if (metrics.num_liquidity_events == 0)
            {
=======
            
            // Reset tick bounds if no liquidity events
            if (metrics.num_liquidity_events == 0) {
>>>>>>> 63ee7ed816b39d13986d84ec473bb891545b53d0:preprocess_data/preprocess_data.cpp
                metrics.min_tick_lower = 0;
                metrics.max_tick_upper = 0;
            }

            windows.push_back(metrics);
            
            // Advance to next window
            current_window_start = window_end;
            
            // REMOVED THE FAULTY OVERFLOW CHECK - the loop conditions already handle termination
        }
        
        if (iteration_count >= MAX_ITERATIONS) {
            cerr << "    Warning: Hit maximum iteration limit for pool " << pool_id << endl;
        }

        pool_windows[pool_id] = windows;
        cout << "    Created " << windows.size() << " time windows" << endl;
    }

    return pool_windows;
}

// ============================================================================
// CSV OUTPUT
// ============================================================================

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

// ============================================================================
// MAIN FUNCTION
// ============================================================================

int main(int argc, char *argv[])
{
    cout << "==================================================" << endl;
    cout << "Uniswap V3 Data Preprocessor for RL Training" << endl;
    cout << "==================================================" << endl;

    string swaps_file = "swaps.csv";
    string liquidity_file = "liquidity.csv";
    string output_file = "aggregated_metrics.csv";
    string summary_file = "pool_summary.csv";
<<<<<<< HEAD:preprocess_data/uniswap_preprocess.cpp
    uint64_t window_size_seconds = 3600;

    if (argc > 1)
        swaps_file = argv[1];
    if (argc > 2)
        liquidity_file = argv[2];
    if (argc > 3)
        output_file = argv[3];
    if (argc > 4)
    {
        try
        {
=======
    uint64_t window_size_seconds = 900;
    
    if (argc > 1) swaps_file = argv[1];
    if (argc > 2) liquidity_file = argv[2];
    if (argc > 3) output_file = argv[3];
    if (argc > 4) {
        try {
>>>>>>> 63ee7ed816b39d13986d84ec473bb891545b53d0:preprocess_data/preprocess_data.cpp
            window_size_seconds = stoull(argv[4]);
        }
        catch (...)
        {
            cerr << "Invalid window size argument\n";
            return 1;
        }
    }

    if (window_size_seconds == 0)
    {
        cerr << "Error: window_size_seconds must be > 0\n";
        return 1;
    }

    cout << "\nConfiguration:" << endl;
    cout << "  Swaps file: " << swaps_file << endl;
    cout << "  Liquidity file: " << liquidity_file << endl;
    cout << "  Output file: " << output_file << endl;
    cout << "  Summary file: " << summary_file << endl;
    cout << "  Window size: " << window_size_seconds << " seconds" << endl;

    cout << "\n[1/4] Loading data..." << endl;
    // cout << "flag" << endl;
    vector<SwapEvent> swaps = load_swaps(swaps_file);
    cout << "flag2" << endl;
    vector<LiquidityEvent> liquidity_events = load_liquidity_events(liquidity_file);

    if (swaps.empty() && liquidity_events.empty())
    {
        cerr << "\nError: No data loaded. Please check your input files." << endl;
        return 1;
    }

    cout << "\n[2/4] Aggregating data by time windows..." << endl;
    map<string, vector<PoolMetrics>> pool_windows =
        aggregate_by_time_windows(swaps, liquidity_events, window_size_seconds);

    cout << "\n[3/4] Writing output files..." << endl;
    write_aggregated_csv(pool_windows, output_file);
    write_pool_summary(pool_windows, summary_file);

    cout << "\n[4/4] Summary Statistics:" << endl;
    cout << "  Total pools processed: " << pool_windows.size() << endl;

    int total_windows = 0;
    for (const auto &pool_pair : pool_windows)
    {
        total_windows += pool_pair.second.size();
    }
    cout << "  Total time windows: " << total_windows << endl;
    cout << "  Average windows per pool: " << (pool_windows.empty() ? 0 : total_windows / pool_windows.size()) << endl;

    cout << "\n==================================================" << endl;
    cout << "Processing complete!" << endl;
    cout << "==================================================" << endl;

    return 0;
}