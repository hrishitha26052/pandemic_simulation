#!/bin/sh
set -eu

c++ -std=c++17 -Wall -Wextra -pedantic src/main.cpp -o build/pandemic
tmpfile=$(mktemp)
trap 'rm -f "$tmpfile"' EXIT

./build/pandemic --n 100 --days 30 --initial 10 --seed 42 \
    --fixed-days --threads 1 --chunks 1 --layout strips --executor sequential >/dev/null
cp daily.csv "$tmpfile"

for executor in sequential pool per-day; do
    for layout in strips interleaved blocks; do
        for threads in 1 2 3 4 7 8 16; do
            for multiplier in 1 2; do
                chunks=$((threads * multiplier))
                ./build/pandemic --n 100 --days 30 --initial 10 --seed 42 \
                    --fixed-days \
                    --threads "$threads" --chunks "$chunks" \
                    --layout "$layout" --executor "$executor" >/dev/null
                if ! cmp -s daily.csv "$tmpfile"; then
                    echo "Mismatch: executor=$executor layout=$layout threads=$threads chunks=$chunks"
                    exit 1
                fi
                echo "Matched: executor=$executor layout=$layout threads=$threads chunks=$chunks"
            done
        done
    done
done
