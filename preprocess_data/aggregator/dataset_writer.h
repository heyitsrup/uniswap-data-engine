#pragma once

#include <string>
#include <vector>
#include <map>
#include "pool_metrics.h"

// ============================================================================
// DATASET WRITER
// Serialises aggregated PoolMetrics to CSV files for downstream consumption
// by the Python RL environment.
//
// Two output files are produced:
//
//   aggregated_metrics.csv  — one row per pool per window, all fields.
//                             This is the primary RL training dataset.
//
//   pool_summary.csv        — one row per pool, cross-window aggregates.
//                             Used for sanity checking and reporting.
//
// Column ordering in the CSV matches the PoolMetrics struct group layout:
//   window identity → price → volume → liquidity → pool state → features
// This ordering makes the engineered features the final columns, which is
// convenient for Python consumers that slice the last N columns as the
// RL state vector.
// ============================================================================

namespace aggregator {

// Write one row per pool per window.
// Returns true on success, false if the file could not be opened.
bool write_aggregated_csv(
    const std::map<std::string, std::vector<PoolMetrics>>& pool_windows,
    const std::string& output_file);

// Write one summary row per pool (cross-window aggregates).
// Returns true on success, false if the file could not be opened.
bool write_pool_summary(
    const std::map<std::string, std::vector<PoolMetrics>>& pool_windows,
    const std::string& output_file);

} // namespace aggregator