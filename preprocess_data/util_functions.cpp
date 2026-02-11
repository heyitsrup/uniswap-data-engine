#include <cstdint>
#include <vector>
#include <iostream>
#include <cmath>

using namespace std;

uint64_t parse_timestamp(const string& ts_str) {
    try {
        return stoull(ts_str);
    } catch (...) {
        return 0;
    }
}

int64_t parse_int64(const string& s) {
    if (s.empty()) return 0;
    try {
        return stoll(s);
    } catch (...) {
        return 0;
    }
}

double safe_stod(const string& s) {
    if (s.empty()) return 0.0;

    char* end = nullptr;
    double v = strtod(s.c_str(), &end);

    if (end == s.c_str()) return 0.0;   // no parse
    if (!isfinite(v)) return 0.0;       // NaN / inf guard

    return v;
}

string trim(const string& str) {
    size_t first = str.find_first_not_of(" \t\r\n\"");
    if (first == string::npos) return "";
    size_t last = str.find_last_not_of(" \t\r\n\"");
    return str.substr(first, last - first + 1);
}

vector<string> split_csv_line(const string& line) {
    vector<string> result;
    string current;
    bool in_quotes = false;
    
    for (char c : line) {
        if (c == '"') {
            in_quotes = !in_quotes;
        } else if (c == ',' && !in_quotes) {
            result.push_back(trim(current));
            current.clear();
        } else {
            current += c;
        }
    }
    result.push_back(trim(current));
    return result;
}

string create_pool_id(const string& token0, const string& token1) {
    return token0 + "_" + token1;
}