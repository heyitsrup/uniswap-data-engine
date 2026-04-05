#include <cmath>
#include <algorithm>
#include <vector>

using namespace std;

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