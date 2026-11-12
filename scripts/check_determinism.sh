#!/bin/sh
set -eu

c++ -std=c++17 -Wall -Wextra -pedantic src/main.cpp -o build/pandemic
tmpfile=$(mktemp)
trap 'rm -f "$tmpfile"' EXIT

./build/pandemic --n 100 --days 30 --initial 10 --seed 42 \
    --threads 1 --layout strips
cp daily.csv "$tmpfile"

for layout in strips interleaved blocks; do
    for threads in 1 2 3 4 7 8 16; do
        ./build/pandemic --n 100 --days 30 --initial 10 --seed 42 \
            --threads "$threads" --layout "$layout"
        if ! cmp -s daily.csv "$tmpfile"; then
            echo "Mismatch: layout=$layout threads=$threads"
            exit 1
        fi
        echo "Matched: layout=$layout threads=$threads"
    done
done
