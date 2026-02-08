#!/bin/bash

# Batch Processing Script for Multiple Uniswap V3 Pools

echo "=========================================================="
echo "Uniswap V3 Multi-Pool Batch Preprocessor"
echo "=========================================================="

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
RAW_DATA_DIR="../raw_data"
OUTPUT_DIR="../processed_data"
WINDOW_SIZE=300  # 5 min default

# Pool names
POOLS=(
    "WISE_ETH_030"
    "ETH_USDT_030"
    "WBTC_ETH_030"
    "USDC_ETH_005"
    "WBTC_USDC_030"
    "WBTC_USDT_030"
    "USDC_ETH_030"
    "LINK_ETH_030"
    "WBTC_cbBTC_001"
)

# Check if preprocessor is compiled
if [ ! -f "uniswap_preprocess" ]; then
    echo -e "${YELLOW}Preprocessor not found. Compiling...${NC}"
    g++ -std=c++17 -O3 -Wall -Wextra -o uniswap_preprocess uniswap_preprocess.cpp
    
    if [ $? -ne 0 ]; then
        echo -e "${RED}Error: Compilation failed!${NC}"
        exit 1
    fi
    echo -e "${GREEN}✓ Compilation successful${NC}"
fi

# Create output directory
mkdir -p "$OUTPUT_DIR"

# Check if raw_data directory exists
if [ ! -d "$RAW_DATA_DIR" ]; then
    echo -e "${RED}Error: $RAW_DATA_DIR directory not found!${NC}"
    echo "Please create the directory and place your CSV files in it."
    echo ""
    echo "Expected structure:"
    echo "  raw_data/"
    echo "    ├── OMIKAMI_USDC_030_swaps.csv"
    echo "    ├── OMIKAMI_USDC_030_liquidity.csv"
    echo "    ├── WISE_ETH_030_swaps.csv"
    echo "    ├── WISE_ETH_030_liquidity.csv"
    echo "    └── ..."
    exit 1
fi

# Parse command line arguments
if [ $# -ge 1 ]; then
    WINDOW_SIZE=$1
fi

echo -e "\n${BLUE}Configuration:${NC}"
echo "  Raw data directory: $RAW_DATA_DIR"
echo "  Output directory: $OUTPUT_DIR"
echo "  Window size: $WINDOW_SIZE seconds"
echo "  Number of pools: ${#POOLS[@]}"

# Process each pool
POOLS_PROCESSED=0
POOLS_FAILED=0
POOLS_SKIPPED=0

echo -e "\n${BLUE}Processing pools...${NC}\n"

for POOL in "${POOLS[@]}"; do
    SWAPS_FILE="$RAW_DATA_DIR/${POOL}_swaps.csv"
    LIQUIDITY_FILE="$RAW_DATA_DIR/${POOL}_liquidity.csv"
    OUTPUT_FILE="$OUTPUT_DIR/${POOL}_aggregated.csv"
    
    echo -e "${YELLOW}[$(($POOLS_PROCESSED + $POOLS_FAILED + $POOLS_SKIPPED + 1))/${#POOLS[@]}] Processing: $POOL${NC}"
    
    # Check if input files exist
    if [ ! -f "$SWAPS_FILE" ]; then
        echo -e "  ${RED}✗ Swaps file not found: $SWAPS_FILE${NC}"
        ((POOLS_SKIPPED++))
        continue
    fi
    
    if [ ! -f "$LIQUIDITY_FILE" ]; then
        echo -e "  ${RED}✗ Liquidity file not found: $LIQUIDITY_FILE${NC}"
        ((POOLS_SKIPPED++))
        continue
    fi
    
    # Check file sizes
    SWAPS_LINES=$(wc -l < "$SWAPS_FILE")
    LIQUIDITY_LINES=$(wc -l < "$LIQUIDITY_FILE")
    
    if [ $SWAPS_LINES -le 1 ] && [ $LIQUIDITY_LINES -le 1 ]; then
        echo -e "  ${YELLOW}⚠ Both files are empty, skipping${NC}"
        ((POOLS_SKIPPED++))
        continue
    fi
    
    echo "  Swaps: $SWAPS_LINES lines, Liquidity: $LIQUIDITY_LINES lines"
    
    # Process the pool
    ./uniswap_preprocess "$SWAPS_FILE" "$LIQUIDITY_FILE" "$OUTPUT_FILE" "$WINDOW_SIZE"
    
    if [ $? -eq 0 ] && [ -f "$OUTPUT_FILE" ]; then
        OUTPUT_LINES=$(wc -l < "$OUTPUT_FILE")
        echo -e "  ${GREEN}✓ Success: Generated $OUTPUT_LINES rows${NC}"
        ((POOLS_PROCESSED++))
    else
        echo -e "  ${RED}✗ Failed to process${NC}"
        ((POOLS_FAILED++))
    fi
    
    echo ""
done

# Combine all outputs into a single file
COMBINED_OUTPUT="$OUTPUT_DIR/all_pools_combined.csv"

if [ $POOLS_PROCESSED -gt 0 ]; then
    echo -e "${BLUE}Combining all pool outputs...${NC}"
    
    # Find first successfully processed file to get header
    FIRST_FILE=""
    for POOL in "${POOLS[@]}"; do
        OUTPUT_FILE="$OUTPUT_DIR/${POOL}_aggregated.csv"
        if [ -f "$OUTPUT_FILE" ]; then
            FIRST_FILE="$OUTPUT_FILE"
            break
        fi
    done
    
    if [ -n "$FIRST_FILE" ]; then
        # Copy header from first file
        head -1 "$FIRST_FILE" > "$COMBINED_OUTPUT"
        
        # Append data from all files (skip headers)
        for POOL in "${POOLS[@]}"; do
            OUTPUT_FILE="$OUTPUT_DIR/${POOL}_aggregated.csv"
            if [ -f "$OUTPUT_FILE" ]; then
                tail -n +2 "$OUTPUT_FILE" >> "$COMBINED_OUTPUT"
            fi
        done
        
        COMBINED_LINES=$(wc -l < "$COMBINED_OUTPUT")
        echo -e "${GREEN}✓ Combined output: $COMBINED_OUTPUT${NC}"
        echo -e "  Total rows: $COMBINED_LINES (including header)"
    fi
    
    # Create a combined summary
    COMBINED_SUMMARY="$OUTPUT_DIR/all_pools_summary.csv"
    FIRST_SUMMARY=""
    
    for POOL in "${POOLS[@]}"; do
        SUMMARY_FILE="$OUTPUT_DIR/pool_summary.csv"
        if [ -f "$SUMMARY_FILE" ]; then
            FIRST_SUMMARY="$SUMMARY_FILE"
            break
        fi
    done
    
    if [ -f "pool_summary.csv" ]; then
        mv pool_summary.csv "$COMBINED_SUMMARY"
        echo -e "${GREEN}✓ Combined summary: $COMBINED_SUMMARY${NC}"
    fi
fi

# Print summary
echo -e "\n=========================================================="
echo -e "${BLUE}Processing Summary${NC}"
echo "=========================================================="
echo -e "${GREEN}Successfully processed: $POOLS_PROCESSED${NC}"
echo -e "${RED}Failed: $POOLS_FAILED${NC}"
echo -e "${YELLOW}Skipped (missing files): $POOLS_SKIPPED${NC}"
echo "=========================================================="

if [ $POOLS_PROCESSED -gt 0 ]; then
    echo -e "\n${GREEN}Output files:${NC}"
    echo "  Individual pools: $OUTPUT_DIR/*_aggregated.csv"
    echo "  Combined dataset: $COMBINED_OUTPUT"
    echo "  Pool summary: $COMBINED_SUMMARY"
    echo ""
    echo -e "${GREEN}Ready for PyTorch DQN training!${NC}"
    echo "Usage: python3 -c \"from data_loader import load_data_for_training; \\"
    echo "       dataset, dataloader, env = load_data_for_training('$COMBINED_OUTPUT')\""
fi

echo ""