#!/usr/bin/env python3
"""Five-repeat, simulation-only D1 measurements for a consistent -O3 build."""
import csv
import re
import statistics
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
binary = root / "build/pandemic"
out = root / "d1_strong_scaling_loop.csv"
raw = root / "d1_strong_repeats.csv"
times_by_threads = {}
all_raw = []

def write_results():
    base = statistics.median(times_by_threads[1]) if 1 in times_by_threads else None
    with out.open("w", newline="") as stream:
        fields = ["threads", "median_seconds", "min_seconds", "max_seconds",
                  "speedup", "efficiency", "karp_flatt"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for threads in sorted(times_by_threads):
            times = times_by_threads[threads]
            median = statistics.median(times)
            speedup = base / median if base else ""
            eff = speedup / threads if base else ""
            kf = "" if threads == 1 or not base else (1 / speedup - 1 / threads) / (1 - 1 / threads)
            writer.writerow({"threads": threads, "median_seconds": median,
                             "min_seconds": min(times), "max_seconds": max(times),
                             "speedup": speedup, "efficiency": eff, "karp_flatt": kf})
    with raw.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["threads", "repeat", "simulation_seconds"])
        writer.writeheader()
        writer.writerows(all_raw)

for threads in (1, 2, 4, 8, 12):
    times_by_threads[threads] = []
    for repeat in range(1, 6):
        command = [str(binary), "--n", "4000", "--days", "200", "--fixed-days",
                   "--initial", "10", "--threads", str(threads), "--chunks", str(threads),
                   "--layout", "strips", "--executor", "pool"]
        result = subprocess.run(command, cwd=root, text=True, capture_output=True)
        if result.returncode:
            raise SystemExit(f"D1 failed: {result.stderr}")
        match = re.search(r"Simulation-only seconds:\s*([0-9.eE+-]+)", result.stdout)
        if not match:
            raise SystemExit("The simulator did not print simulation-only time.")
        seconds = float(match.group(1))
        times_by_threads[threads].append(seconds)
        all_raw.append({"threads": threads, "repeat": repeat, "simulation_seconds": seconds})
        write_results()
        print(f"threads={threads}, repeat={repeat}, simulation_seconds={seconds:.2f}", flush=True)
    print(f"D1 {threads} threads median={statistics.median(times_by_threads[threads]):.2f}s; "
          f"range={min(times_by_threads[threads]):.2f}-{max(times_by_threads[threads]):.2f}s", flush=True)
print(f"Saved {out.name} and {raw.name}.", flush=True)
