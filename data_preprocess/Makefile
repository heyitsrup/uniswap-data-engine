# Makefile for Uniswap V3 Data Preprocessor

CXX = g++
CXXFLAGS = -std=c++17 -O3 -Wall -Wextra
TARGET = uniswap_preprocessor
SRC = uniswap_preprocessor.cpp

all: $(TARGET)

$(TARGET): $(SRC)
	$(CXX) $(CXXFLAGS) -o $(TARGET) $(SRC)

clean:
	rm -f $(TARGET)

debug: CXXFLAGS = -std=c++17 -g -Wall -Wextra
debug: $(TARGET)

.PHONY: all clean debug