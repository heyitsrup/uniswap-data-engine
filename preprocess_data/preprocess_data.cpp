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

#include "ingestion/data_loader.h"

auto data = ingestion::load_all("swaps.csv", "liquidity.csv");

using namespace std;

int main(int argc, char *argv[])
{
    cout << "==================================================" << endl;
    cout << "Uniswap V3 Data Preprocessor for RL Training" << endl;
    cout << "==================================================" << endl;

    string swaps_file = "swaps.csv";
    string liquidity_file = "liquidity.csv";
    string output_file = "aggregated_metrics.csv";
    string summary_file = "pool_summary.csv";
    uint64_t window_size_seconds = 900;
    
    if (argc > 1) swaps_file = argv[1];
    if (argc > 2) liquidity_file = argv[2];
    if (argc > 3) output_file = argv[3];
    if (argc > 4) {
        try {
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