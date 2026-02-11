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
    
    size_t last = str.find_last_not_of(" \t\r\n\"");
    return str.substr(first, last - first + 1);
}

// COMPLETELY REWRITTEN - SAFER CSV PARSER
vector<string> split_csv_line(const string& line) {
    vector<string> result;
    
    if (line.empty()) {
        return result;
    }
    
    // Use stringstream approach - much safer
    stringstream ss(line);
    string field;
    
    while (getline(ss, field, ',')) {
        result.push_back(trim(field));
    }
    
    return result;
}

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
}