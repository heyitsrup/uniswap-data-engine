#!/bin/bash

# Setup Script for Uniswap V3 Multi-Pool Processing

echo "=========================================================="
echo "Uniswap V3 Data Processing - Initial Setup"
echo "=========================================================="

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "\n${BLUE}Creating directory structure...${NC}"

# Create directories
mkdir -p raw_data
mkdir -p processed_data

echo -e "${GREEN}✓ Created raw_data/ directory${NC}"
echo -e "${GREEN}✓ Created processed_data/ directory${NC}"

# Pool names
POOLS=(
    "OMIKAMI_USDC_030"
    "WISE_ETH_030"
    "ETH_USDT_030"
    "WBTC_ETH_030"
    "USDC_ETH_005"
    "WBTC_USDC_030"
    "WHITE_ETH_001"
    "WBTC_USDT_030"
    "USDC_ETH_030"
    "LINK_ETH_030"
    "WBTC_cbBTC_001"
    "PEPE_ETH_030"
)

echo -e "\n${BLUE}Expected CSV files:${NC}"
echo ""
for POOL in "${POOLS[@]}"; do
    echo "  raw_data/${POOL}_swaps.csv"
    echo "  raw_data/${POOL}_liquidity.csv"
done

echo -e "\n${BLUE}Compiling preprocessor...${NC}"
if [ -f "uniswap_preprocessor.cpp" ]; then
    g++ -std=c++17 -O3 -Wall -Wextra -o uniswap_preprocessor uniswap_preprocessor.cpp
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ Compilation successful${NC}"
    else
        echo -e "${YELLOW}⚠ Compilation failed${NC}"
        echo "Please check your g++ installation"
    fi
else
    echo -e "${YELLOW}⚠ uniswap_preprocessor.cpp not found${NC}"
fi

echo -e "\n${BLUE}Setup complete!${NC}"
echo ""
echo "=========================================================="
echo "Next Steps:"
echo "=========================================================="
echo ""
echo "1. Place your CSV files in the raw_data/ directory:"
echo "   - Each pool needs 2 files: *_swaps.csv and *_liquidity.csv"
echo ""
echo "2. Verify your data:"
echo "   python3 verify_data.py"
echo ""
echo "3. Process all pools:"
echo "   ./process_all_pools.sh"
echo ""
echo "   Or with custom window size (e.g., 15 minutes):"
echo "   ./process_all_pools.sh 900"
echo ""
echo "4. Use with PyTorch:"
echo "   python3 -c \"from data_loader import load_data_for_training; \\"
echo "   dataset, dataloader, env = load_data_for_training('processed_data/all_pools_combined.csv')\""
echo ""
echo "=========================================================="
echo ""

# Show current status
if [ "$(ls -A raw_data 2>/dev/null)" ]; then
    echo -e "${YELLOW}Files found in raw_data/:${NC}"
    ls -lh raw_data/ | tail -n +2 | awk '{print "  " $9 " (" $5 ")"}'
else
    echo -e "${YELLOW}No files in raw_data/ yet${NC}"
fi

echo ""