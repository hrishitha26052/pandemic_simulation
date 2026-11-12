# OOPD Assignment 3: Pandemic Spread Simulation

C++17 implementation for the CSE600/OOPD Assignment 3. It simulates disease spread on a finite square grid and studies deterministic parallel updates, asynchronous snapshots and sweeps, performance, and epidemiology.

## Build

```sh
mkdir -p build
c++ -O3 -std=c++17 -pthread src/main.cpp -o build/pandemic
c++ -O3 -std=c++17 -pthread src/sweep.cpp -o build/sweep
c++ -O3 -std=c++17 -pthread src/epidemiology.cpp -o build/epidemiology
```

Example run:

```sh
./build/pandemic --n 100 --days 30 --initial 10 --seed 42 \
  --threads 4 --chunks 8 --layout strips --executor pool
```

The simulation stops at extinction or the day limit by default. Use `--fixed-days` for fixed-work timing. It writes daily totals and a deterministic checksum to `daily.csv`.

## Features

- Cell/day/stream hash-based random numbers for identical sequential and parallel results.
- Two-grid updates with local worker counts; row strips, square blocks, and interleaved rows.
- Reusable thread pool and thread-per-day executors; configurable task chunk count.
- Masks and threshold-triggered lockdown.
- Blocking and asynchronous PPM snapshots with a pending-write limit and optional simulated I/O latency.
- Asynchronous parameter sweeps that report results in completion order and support a time limit.

## Source and scripts

- `src/main.cpp`: sequential and threaded simulation, CSV output, interventions, snapshots.
- `src/sweep.cpp`: asynchronous multi-run parameter sweep.
- `src/epidemiology.cpp`: Part E experiment runner.
- `scripts/check_determinism.sh`: compares sequential and threaded outputs across layouts, thread counts, chunk counts, and executors.
- `scripts/run_d1_strong.py`: optimized strong-scaling repetitions, including 12 threads.
- `scripts/run_d_followups.py`, `scripts/run_d3_sequential.py`: D2–D5 and executor crossover measurements.
- `scripts/run_part_e.sh`: ten-seed epidemiology experiments.
- `scripts/plot_*.py`: create report figures from experiment CSVs.

The completed report is included as `OOPD_Assignment_3_MT26952.docx`. Generated CSV, PPM, PDF, and graph files are ignored by Git; upload those result files with the report through Google Classroom.
