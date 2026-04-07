#include <iostream>
#include <string>
#include <stdexcept>

#include "ingestion/data_loader.h"
#include "aggregator/time_windowing.h"
#include "aggregator/dataset_writer.h"

using namespace std;

// ============================================================================
// PREPROCESS_DATA
// Entry point for the Uniswap V3 data preprocessing pipeline.
//
// Pipeline stages:
//   [1] Ingest   — load_all()                  (ingestion::data_loader)
//   [2] Aggregate — aggregate_by_time_windows() (aggregator::time_windowing)
//                   internally delegates to:
//                     engine::PoolState          (pool_state)
//                     engine::compute_price_metrics / compute_volume_metrics
//                                                (metrics_calculator)
//                     engine::compute_all_features (feature_engineer)
//   [3] Export   — write_aggregated_csv()       (aggregator::dataset_writer)
//                  write_pool_summary()          (aggregator::dataset_writer)
//
// This file contains no computation. It parses arguments, configures the
// pipeline, calls each stage in order, and reports the outcome.
// ============================================================================

static void print_usage(const char* prog) {
    cerr << "Usage: " << prog
         << " <swaps.csv> <liquidity.csv> <output.csv> <summary.csv>"
         << " [window_seconds] [volatility_lookback]\n"
         << "\n"
         << "  swaps.csv           Raw swap events from Codex.io ingestion\n"
         << "  liquidity.csv       Raw mint/burn events from Codex.io ingestion\n"
         << "  output.csv          Per-pool per-window feature dataset (RL training input)\n"
         << "  summary.csv         Per-pool cross-window summary statistics\n"
         << "  window_seconds      Aggregation window duration in seconds (default: 3600)\n"
         << "  volatility_lookback Trailing window count for rolling volatility (default: 24)\n"
         << "\n"
         << "Example (1-hour windows, 24-hour rolling volatility):\n"
         << "  " << prog << " swaps.csv liquidity.csv features.csv summary.csv 3600 24\n";
}

int main(int argc, char* argv[]) {

    cout << "==================================================\n"
         << " Uniswap V3 Data Preprocessing Pipeline\n"
         << "==================================================\n\n";

    // -------------------------------------------------------------------------
    // ARGUMENT PARSING
    // -------------------------------------------------------------------------
    if (argc < 5) {
        print_usage(argv[0]);
        return 1;
    }

    string swaps_file     = argv[1];
    string liquidity_file = argv[2];
    string output_file    = argv[3];
    string summary_file   = argv[4];

    aggregator::AggregationConfig config;

    if (argc > 5) {
        try {
            config.window_size_seconds = stoull(argv[5]);
        } catch (...) {
            cerr << "Error: invalid window_seconds argument: " << argv[5] << "\n";
            return 1;
        }
    }

    if (argc > 6) {
        try {
            config.volatility_lookback = stoull(argv[6]);
        } catch (...) {
            cerr << "Error: invalid volatility_lookback argument: " << argv[6] << "\n";
            return 1;
        }
    }

    if (config.window_size_seconds == 0) {
        cerr << "Error: window_seconds must be > 0\n";
        return 1;
    }
    if (config.volatility_lookback < 2) {
        cerr << "Error: volatility_lookback must be >= 2\n";
        return 1;
    }

    cout << "Configuration:\n"
         << "  Swaps file:          " << swaps_file              << "\n"
         << "  Liquidity file:      " << liquidity_file          << "\n"
         << "  Output file:         " << output_file             << "\n"
         << "  Summary file:        " << summary_file            << "\n"
         << "  Window size:         " << config.window_size_seconds << " seconds\n"
         << "  Volatility lookback: " << config.volatility_lookback << " windows\n\n";

    // -------------------------------------------------------------------------
    // STAGE 1 — INGEST
    // -------------------------------------------------------------------------
    cout << "[1/3] Loading and deduplicating data...\n";

    ingestion::LoadResult data = ingestion::load_all(swaps_file, liquidity_file);

    cout << "\n  Ingestion summary:\n"
         << "    Swap events loaded:            " << data.swaps.size()                   << "\n"
         << "    Swap duplicates removed:        " << data.duplicates_removed_swaps       << "\n"
         << "    Swap malformed rows:            " << data.malformed_rows_swaps           << "\n"
         << "    Liquidity events loaded:        " << data.liquidity_events.size()        << "\n"
         << "    Liquidity duplicates removed:   " << data.duplicates_removed_liquidity   << "\n"
         << "    Liquidity malformed rows:       " << data.malformed_rows_liquidity       << "\n";

    if (data.swaps.empty() && data.liquidity_events.empty()) {
        cerr << "\nError: No data loaded. Check input files and paths.\n";
        return 1;
    }

    // -------------------------------------------------------------------------
    // STAGE 2 — AGGREGATE
    // -------------------------------------------------------------------------
    cout << "\n[2/3] Running aggregation and feature engineering...\n";

    map<string, vector<PoolMetrics>> pool_windows;
    try {
        pool_windows = aggregator::aggregate_by_time_windows(
            data.swaps,
            data.liquidity_events,
            config);
    } catch (const exception& e) {
        cerr << "\nError during aggregation: " << e.what() << "\n";
        return 1;
    }

    if (pool_windows.empty()) {
        cerr << "\nError: Aggregation produced no output. Check timestamps in input files.\n";
        return 1;
    }

    // -------------------------------------------------------------------------
    // STAGE 3 — EXPORT
    // -------------------------------------------------------------------------
    cout << "\n[3/3] Writing output files...\n";

    bool csv_ok     = aggregator::write_aggregated_csv(pool_windows, output_file);
    bool summary_ok = aggregator::write_pool_summary(pool_windows, summary_file);

    if (!csv_ok || !summary_ok) {
        cerr << "\nError: One or more output files could not be written.\n";
        return 1;
    }

    // -------------------------------------------------------------------------
    // FINAL REPORT
    // -------------------------------------------------------------------------
    int total_windows = 0;
    for (const auto& [pool_id, windows] : pool_windows)
        total_windows += static_cast<int>(windows.size());

    cout << "\n==================================================\n"
         << " Pipeline complete\n"
         << "==================================================\n"
         << "  Pools processed:        " << pool_windows.size() << "\n"
         << "  Total windows produced: " << total_windows       << "\n"
         << "  Avg windows per pool:   "
         << (pool_windows.empty() ? 0 : total_windows / static_cast<int>(pool_windows.size()))
         << "\n"
         << "  Feature dataset:        " << output_file  << "\n"
         << "  Pool summary:           " << summary_file << "\n";

    return 0;
}