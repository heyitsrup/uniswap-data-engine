#include "data_loader.h"
#include "swap_event.h"
#include "liquidity_event.h"

#include <iostream>
#include <fstream>
#include <sstream>
#include <algorithm>
#include <unordered_set>
#include <cmath>

using namespace std;

namespace ingestion {

static uint64_t parse_timestamp(const string& s) {
    if (s.empty()) return 0;
    try { return stoull(s); } catch (...) { return 0; }
}

static int64_t parse_int64(const string& s) {
    if (s.empty()) return 0;
    try { return stoll(s); } catch (...) { return 0; }
}

static double safe_stod(const string& s) {
    if (s.empty()) return 0.0;
    try {
        double v = stod(s);
        return isfinite(v) ? v : 0.0;
    } catch (...) { return 0.0; }
}

static string trim(const string& str) {
    if (str.empty()) return "";
    size_t first = str.find_first_not_of(" \t\r\n\"");
    if (first == string::npos) return "";
    size_t last = str.find_last_not_of(" \t\r\n\"");
    return str.substr(first, last - first + 1);
}

static vector<string> split_csv_line(const string& line) {
    vector<string> result;
    stringstream ss(line);
    string field;
    while (getline(ss, field, ',')) {
        result.push_back(trim(field));
    }
    return result;
}

static string create_pool_id(const string& token0, const string& token1) {
    if (token0.empty() || token1.empty()) return "INVALID_POOL";
    return token0 + "_" + token1;
}

static string make_dedup_key(const string& tx_hash, int64_t log_index) {
    return tx_hash + ":" + to_string(log_index);
}

// ============================================================================
// LOAD SWAPS
// ============================================================================

vector<SwapEvent> load_swaps(const string& filename,
                             int& out_duplicates_removed,
                             int& out_malformed_rows) {
    out_duplicates_removed = 0;
    out_malformed_rows     = 0;

    vector<SwapEvent> swaps;
    swaps.reserve(2000);

    ifstream file(filename);
    if (!file.is_open()) {
        cerr << "[ingestion] Error: Cannot open swaps file: " << filename << endl;
        return swaps;
    }

    // Keys of every event successfully loaded - used to detect duplicates.
    unordered_set<string> seen_keys;

    string line;
    getline(file, line); // Skip header row

    int line_num = 1;
    while (getline(file, line)) {
        line_num++;
        if (line.empty()) continue;

        auto fields = split_csv_line(line);
        if (fields.size() != 11) {
            cerr << "[ingestion] Malformed swap row at line " << line_num
                 << " (got " << fields.size() << " fields, expected 11)\n";
            out_malformed_rows++;
            continue;
        }

        SwapEvent swap;
        try {
            swap.timestamp          = parse_timestamp(fields[0]);
            swap.block_number       = parse_int64(fields[1]);
            swap.transaction_hash   = fields[2];
            swap.log_index          = parse_int64(fields[3]);
            swap.event_type         = fields[4];
            swap.event_display_type = fields[5];
            swap.maker              = fields[6];
            swap.token0_address     = fields[7];
            swap.token1_address     = fields[8];
            swap.amount0            = safe_stod(fields[9]);
            swap.amount1            = safe_stod(fields[10]);
            swap.pool_id            = create_pool_id(swap.token0_address, swap.token1_address);
        } catch (const exception& e) {
            cerr << "[ingestion] Exception parsing swap at line " << line_num
                 << ": " << e.what() << "\n";
            out_malformed_rows++;
            continue;
        }

        // Deduplication check
        string key = make_dedup_key(swap.transaction_hash, swap.log_index);
        if (seen_keys.count(key)) {
            out_duplicates_removed++;
            continue; // Drop duplicate
        }
        seen_keys.insert(key);
        swaps.push_back(swap);
    }

    file.close();
    cout << "[ingestion] Loaded " << swaps.size() << " swap events from " << filename
         << " (duplicates removed: " << out_duplicates_removed
         << ", malformed rows: "     << out_malformed_rows << ")\n";
    return swaps;
}

// ============================================================================
// LOAD LIQUIDITY EVENTS
// ============================================================================

vector<LiquidityEvent> load_liquidity_events(const string& filename,
                                             int& out_duplicates_removed,
                                             int& out_malformed_rows) {
    out_duplicates_removed = 0;
    out_malformed_rows     = 0;

    vector<LiquidityEvent> events;
    unordered_set<string>  seen_keys;

    ifstream file(filename);
    if (!file.is_open()) {
        cerr << "[ingestion] Error: Cannot open liquidity file: " << filename << endl;
        return events;
    }

    string line;
    getline(file, line); // Skip header row

    int line_num = 1;
    while (getline(file, line)) {
        line_num++;
        if (line.empty()) continue;

        auto fields = split_csv_line(line);
        if (fields.size() != 15) {
            cerr << "[ingestion] Malformed liquidity row at line " << line_num
                 << " (got " << fields.size() << " fields, expected 15)\n";
            out_malformed_rows++;
            continue;
        }

        LiquidityEvent event;
        try {
            event.timestamp          = parse_timestamp(fields[0]);
            event.block_number       = parse_int64(fields[1]);
            event.transaction_hash   = fields[2];
            event.log_index          = parse_int64(fields[3]);
            event.event_type         = fields[4];
            event.event_display_type = fields[5];
            event.maker              = fields[6];
            event.token0_address     = fields[7];
            event.token1_address     = fields[8];
            event.amount0            = safe_stod(fields[9]);
            event.amount1            = safe_stod(fields[10]);
            event.amount0_shifted    = safe_stod(fields[11]);
            event.amount1_shifted    = safe_stod(fields[12]);
            event.tick_lower         = parse_int64(fields[13]);
            event.tick_upper         = parse_int64(fields[14]);
            event.pool_id            = create_pool_id(event.token0_address, event.token1_address);
        } catch (const exception& e) {
            cerr << "[ingestion] Exception parsing liquidity event at line " << line_num
                 << ": " << e.what() << "\n";
            out_malformed_rows++;
            continue;
        }

        // Deduplication check
        string key = make_dedup_key(event.transaction_hash, event.log_index);
        if (seen_keys.count(key)) {
            out_duplicates_removed++;
            continue;
        }
        seen_keys.insert(key);
        events.push_back(event);
    }

    file.close();
    cout << "[ingestion] Loaded " << events.size() << " liquidity events from " << filename
         << " (duplicates removed: " << out_duplicates_removed
         << ", malformed rows: "     << out_malformed_rows << ")\n";
    return events;
}

// ============================================================================
// CONVENIENCE WRAPPER
// ============================================================================

LoadResult load_all(const string& swaps_file, const string& liquidity_file) {
    LoadResult result;
    result.swaps = load_swaps(
        swaps_file,
        result.duplicates_removed_swaps,
        result.malformed_rows_swaps
    );
    result.liquidity_events = load_liquidity_events(
        liquidity_file,
        result.duplicates_removed_liquidity,
        result.malformed_rows_liquidity
    );
    return result;
}

}