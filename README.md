# OOPD Assignment 3: Pandemic Spread Simulation

This repository contains the C++17 implementation for the pandemic simulation assignment. The program models an infectious disease on a square grid and provides sequential, threaded, asynchronous, performance, and epidemiology components.

The final report is available as [`report.pdf`](report.pdf). It includes an original design flowchart and the results and discussion for each assignment part.

## Build

```sh
mkdir -p build
c++ -O3 -std=c++17 -pthread src/main.cpp -o build/pandemic
c++ -O3 -std=c++17 -pthread src/sweep.cpp -o build/sweep
c++ -O3 -std=c++17 -pthread src/epidemiology.cpp -o build/epidemiology
```

Example simulation:

```sh
./build/pandemic --n 100 --days 30 --initial 10 --seed 42 \
  --threads 4 --chunks 8 --layout strips --executor pool
```

By default, a simulation stops when infection reaches zero or the day limit. Use `--fixed-days` to perform the same number of days in timing runs. The program writes daily state totals, effective transmission probability, and a grid checksum to `daily.csv`.

## Implementation by assignment task

### Part A: Sequential simulation

`src/main.cpp` reads model settings from command line options, creates the initial population, and updates one grid day at a time. Each update reads from the current grid and writes to the next grid. Random decisions use a hash of the seed, day, cell, and decision type so a run is repeatable. The program writes state totals and a checksum for each day to CSV.

### Part B: Threaded simulation

`src/main.cpp` supports threads created for each day and a reusable thread pool. It divides the work into row strips, square blocks, or interleaved rows. The number of chunks can differ from the number of threads. Each worker updates its own cells and returns local state counts; the main thread combines the counts after workers finish. `scripts/check_determinism.sh` compares threaded CSV output with the sequential result across thread counts, layouts, chunk counts, and executors.

### Part C1: Background snapshot writer

The main program can save PPM images either in the simulation thread or in asynchronous writer tasks. The asynchronous writer receives a copy of the grid so later simulation updates cannot change the image being written. A pending write limit, optional I/O delay, end of run waiting, and write failure reporting are included.

### Part C2: Parameter sweep

`src/sweep.cpp` submits independent simulations as asynchronous tasks. Each result includes the peak infected fraction, peak day, total infections, deaths, and run duration. Results are written as they finish, progress is reported, and a time limit reports runs that were not started.

### Part D1: Strong scaling

`scripts/run_d1_strong.py` repeats fixed size simulations at several worker counts. It records simulation loop time and calculates speedup, efficiency, and the Karp–Flatt estimate for the report graphs.

### Part D2: Weak scaling

`scripts/run_d_followups.py` increases the grid with the worker count while holding the approximate cells per worker constant. It records time and efficiency to show how runtime changes as the total work grows.

### Part D3: Task size and grid division

The performance scripts vary the number of chunks, compare row strips, blocks, and interleaved rows, and measure thread per day against the reusable pool on small grids. `scripts/run_d3_sequential.py` provides the sequential timing reference for the executor comparison.

### Part D4: Parallel work within one run or across runs

The follow up performance script runs 32 independent simulations using different allocations of workers between simultaneous runs. It records total time and completed runs per second.

### Part D5: Overlapping snapshot I/O

The performance script compares a run without snapshots, blocking snapshots, and asynchronous snapshots at different intervals and simulated write delays. It also varies the pending write limit to measure how much I/O time is hidden and the effect of keeping more grid copies in memory.

### Part E: Epidemiology

`src/epidemiology.cpp` runs the default model and sweeps transmission probability, vaccination, masks, and lockdown across multiple seeds. It also computes a standard SIR comparison. `scripts/run_part_e.sh` runs the experiments, and the plotting scripts create the epidemiology figures used in the report.

## Source and experiment scripts

- `src/main.cpp`: Parts A, B, and C1.
- `src/sweep.cpp`: Part C2.
- `src/epidemiology.cpp`: Part E experiments and SIR comparison.
- `scripts/check_determinism.sh`: Part B reproducibility checks.
- `scripts/run_d1_strong.py`: Part D1 measurements.
- `scripts/run_d_followups.py` and `scripts/run_d3_sequential.py`: Parts D2 through D5 and sequential crossover measurements.
- `scripts/run_part_e.sh`: Part E runs across seeds.
- `scripts/plot_*.py`: generate report figures from experiment CSV files.

Generated CSV files, PPM snapshots, and graph images are kept out of the repository. The final report PDF is included as requested.
