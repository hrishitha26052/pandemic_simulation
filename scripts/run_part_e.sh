#!/bin/sh
set -eu
c++ -std=c++17 -O3 -Wall -Wextra -pedantic -pthread src/epidemiology.cpp -o build/epidemiology
./build/epidemiology --n 500 --days 300 --seeds 10
python3 scripts/plot_part_e.py
