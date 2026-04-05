#include "metrics_calculator.h"

#include <algorithm>
#include <cmath>
#include <numeric>
#include <iostream>

using namespace std;

namespace engine {

// ============================================================================
// ROLLING VOLATILITY BUFFER
// ============================================================================

RollingVolatilityBuffer::RollingVolatilityBuffer(size_t window_count)
    : capacity_(window_count) {
    if (capacity_ < 2) {
        cerr << "[metrics] Warning: RollingVolatilityBuffer capacity set to "
             << capacity_ << "; minimum meaningful value is 2. Clamping to 2.\n";
        capacity_ = 2;
    }
}

void RollingVolatilityBuffer::push(double log_return) {
    if (!isfinite(log_return)) return; // Discard NaN / Inf — don't corrupt buffer

    returns_.push_back(log_return);
    if (returns_.size() > capacity_) {
        returns_.pop_front(); // Evict oldest observation
    }
}

double RollingVolatilityBuffer::volatility() const {
    if (returns_.size() < 2) return 0.0;

    // Population mean
    double mean = 0.0;
    for (double r : returns_) mean += r;
    mean /= static_cast<double>(returns_.size());

    // Sample variance (Bessel-corrected, n-1 denominator)
    // Using n-1 rather than n because we are estimating population variance
    // from a sample of windows, not computing a closed population statistic.
    double variance = 0.0;
    for (double r : returns_) {
        double diff = r - mean;
        variance += diff * diff;
    }
    variance /= static_cast<double>(returns_.size() - 1);

    return sqrt(variance);
}

size_t RollingVolatilityBuffer::size() const {
    return returns_.size();
}

// ============================================================================
// PRICE METRICS — TWAP + OHLC
// ============================================================================

// Instantaneous price from a single swap.
// Uniswap V3 convention: amount0 and amount1 are signed.
// |amount1| / |amount0| gives token1-per-token0 price.
// Returns 0.0 if amount0 is effectively zero (avoid divide-by-zero).
static double swap_price(const SwapEvent& swap) {
    if (abs(swap.amount0) < 1e-18) return 0.0;
    double p = abs(swap.amount1) / abs(swap.amount0);
    return isfinite(p) ? p : 0.0;
}

WindowPriceMetrics compute_price_metrics(
    const vector<SwapEvent>& window_swaps,
    uint64_t window_start,
    uint64_t window_end)
{
    WindowPriceMetrics m{};
    m.low_price = numeric_limits<double>::max();

    if (window_swaps.empty() || window_end <= window_start) {
        m.low_price = 0.0;
        return m;
    }

    m.num_swaps = static_cast<int>(window_swaps.size());

    // Collect (timestamp, price) pairs, sorted chronologically.
    // window_swaps is assumed to already be filtered to this window and sorted
    // by the aggregator — we do not re-sort here.
    vector<pair<uint64_t, double>> timed_prices;
    timed_prices.reserve(window_swaps.size());

    for (const auto& swap : window_swaps) {
        double p = swap_price(swap);
        if (p > 0.0) {
            timed_prices.emplace_back(swap.timestamp, p);
        }
    }

    if (timed_prices.empty()) {
        m.low_price = 0.0;
        return m;
    }

    // OHLC
    m.open_price = timed_prices.front().second;
    m.close_price = timed_prices.back().second;

    vector<double> prices;
    prices.reserve(timed_prices.size());
    for (const auto& [ts, p] : timed_prices) {
        prices.push_back(p);
        m.high_price = max(m.high_price, p);
        m.low_price  = min(m.low_price,  p);
    }

    m.median_price = calculate_median(prices);

    // -----------------------------------------------------------------------
    // TWAP — time-weighted average price
    // Each price observation is weighted by the duration it persisted:
    //   - observation i is active from its timestamp until the timestamp of
    //     observation i+1 (or window_end for the final observation)
    //   - weight = active_duration / total_window_duration
    // This is the standard TWAP formulation and is more robust than an
    // arithmetic mean because large one-off trades get proportionally smaller
    // weight if they were quickly followed by another swap.
    // -----------------------------------------------------------------------
    double window_duration = static_cast<double>(window_end - window_start);
    double weighted_sum    = 0.0;

    for (size_t i = 0; i < timed_prices.size(); ++i) {
        uint64_t obs_start = timed_prices[i].first;
        uint64_t obs_end   = (i + 1 < timed_prices.size())
                                 ? timed_prices[i + 1].first
                                 : window_end;

        // Clamp to window boundaries — timestamps should already be within
        // the window, but guard against off-by-one from the aggregator.
        obs_start = max(obs_start, window_start);
        obs_end   = min(obs_end,   window_end);

        if (obs_end <= obs_start) continue;

        double duration = static_cast<double>(obs_end - obs_start);
        double weight   = duration / window_duration;
        weighted_sum   += timed_prices[i].second * weight;
    }

    m.twap = weighted_sum;

    // Log return: log(close / open)
    if (m.open_price > 1e-18 && m.close_price > 0.0) {
        double lr = log(m.close_price / m.open_price);
        m.log_return = isfinite(lr) ? lr : 0.0;
    }

    m.price_range = m.high_price - m.low_price;

    return m;
}

// ============================================================================
// VOLUME METRICS — directional split
// ============================================================================

// Swap direction in Uniswap V3:
//   amount0 > 0 → token0 flowing INTO the pool  (user is selling token0, buying token1)
//   amount0 < 0 → token0 flowing OUT of the pool (user is buying token0, selling token1)
// We label "buy" as token0 entering the pool (amount0 > 0) for consistency.
// The feature_engineer uses the ratio of these to compute trade flow imbalance.

WindowVolumeMetrics compute_volume_metrics(const vector<SwapEvent>& window_swaps) {
    WindowVolumeMetrics v{};

    for (const auto& swap : window_swaps) {
        double abs0 = abs(swap.amount0);
        double abs1 = abs(swap.amount1);

        v.total_volume_token0 += abs0;
        v.total_volume_token1 += abs1;

        if (swap.amount0 > 0.0) {
            // Token0 entering pool — token0 sell / token1 buy
            v.buy_volume_token0  += abs0;
            v.sell_volume_token1 += abs1;
        } else {
            // Token0 leaving pool — token0 buy / token1 sell
            v.sell_volume_token0 += abs0;
            v.buy_volume_token1  += abs1;
        }
    }

    return v;
}

// ============================================================================
// MEDIAN
// ============================================================================

double calculate_median(vector<double> values) {
    if (values.empty()) return 0.0;
    size_t n = values.size();
    sort(values.begin(), values.end());
    return (n % 2 == 0)
        ? (values[n / 2 - 1] + values[n / 2]) / 2.0
        : values[n / 2];
}

} // namespace engine