#!/bin/sh
set -eu

c++ -std=c++17 -Wall -Wextra -pedantic src/main.cpp -o build/pandemic
tmpfile=$(mktemp)
trap 'rm -f "$tmpfile"' EXIT

./build/pandemic --n 100 --days 30 --initial 10 --seed 42 --threads 1
cp daily.csv "$tmpfile"

for threads in 2 3 4 7 8 16; do
    ./build/pandemic --n 100 --days 30 --initial 10 --seed 42 --threads "$threads"
    if ! cmp -s daily.csv "$tmpfile"; then
        echo "Mismatch with $threads threads"
        exit 1
    fi
    echo "Matched with $threads threads"
done
