#!/usr/bin/env python3
"""Repeatable D2-D5 follow-up experiments. Run only after the D1 timing sweep."""
import csv, math, os, re, statistics, subprocess, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BIN=ROOT/"build/pandemic"
OUT=ROOT
SIM_RE=re.compile(r"Simulation-only seconds:\s*([0-9.eE+-]+)")

def execute(label, args, repeat, experiment, fields=None, total_wall=True):
    rows=[]
    for rep in range(1,repeat+1):
        with tempfile.TemporaryDirectory(prefix="pandemic-exp-") as td:
            start=time.perf_counter()
            p=subprocess.run([str(BIN),*map(str,args)],cwd=td,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            wall=time.perf_counter()-start
            if p.returncode:
                raise RuntimeError(f"{label} failed: {p.stderr[-1200:]}")
            m=SIM_RE.search(p.stdout)
            sim=float(m.group(1)) if m else float("nan")
            rows.append({"experiment":experiment,"label":label,"repeat":rep,
                         "simulation_seconds":sim,"wall_seconds":wall,**(fields or {})})
            print(f"{experiment}: {label} repeat {rep}/{repeat} wall={wall:.3f}s sim={sim:.3f}s",flush=True)
    return rows

def write_csv(path, rows):
    if not rows:return
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with open(path,"w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)

allrows=[]
# D2: fixed cells per thread; 100 days, 5 repetitions at each level.
for t in (1,2,4,8):
    n=round(500*math.sqrt(t))
    args=["--n",n,"--days",100,"--fixed-days","--initial",10,"--threads",t,"--chunks",t,"--layout","strips","--executor","pool"]
    allrows+=execute(f"T{t}_N{n}",args,5,"D2",{"threads":t,"N":n,"chunks":t,"layout":"strips"})
write_csv(OUT/"d2_weak_scaling.csv",[r for r in allrows if r["experiment"]=="D2"])

# D3a: chunk count and D3b: layouts. Use the six-core hardware count reported by system_profiler.
P=6; N=500; DAYS=30
for mult in (1,2,4,8,16,32,64):
    c=P*mult
    args=["--n",N,"--days",DAYS,"--fixed-days","--initial",10,"--threads",P,"--chunks",c,"--layout","strips","--executor","pool"]
    allrows+=execute(f"C{c}",args,5,"D3_chunks",{"threads":P,"N":N,"chunks":c,"layout":"strips"})
for layout in ("strips","blocks","interleaved"):
    args=["--n",N,"--days",DAYS,"--fixed-days","--initial",10,"--threads",P,"--chunks",P*4,"--layout",layout,"--executor","pool"]
    allrows+=execute(layout,args,5,"D3_layout",{"threads":P,"N":N,"chunks":P*4,"layout":layout})
for n in (50,100,250,500,1000):
    for executor in ("per-day","pool"):
        args=["--n",n,"--days",30,"--fixed-days","--initial",10,"--threads",P,"--chunks",P,"--layout","strips","--executor",executor]
        allrows+=execute(f"N{n}_{executor}",args,5,"D3_executor",{"threads":P,"N":n,"chunks":P,"layout":"strips","executor":executor})
write_csv(OUT/"d3_work_units.csv",[r for r in allrows if r["experiment"].startswith("D3")])

# D4: 32 independent runs; distribute the six physical cores between run-level and within-run parallelism.
def one_d4(seed, threads):
    args=["--n",300,"--days",60,"--fixed-days","--initial",10,"--seed",seed,"--threads",threads,"--chunks",threads,"--layout","strips","--executor","pool"]
    with tempfile.TemporaryDirectory(prefix="pandemic-d4-") as td:
        start=time.perf_counter()
        p=subprocess.run([str(BIN),*map(str,args)],cwd=td,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        if p.returncode: raise RuntimeError(p.stderr[-1000:])
        return time.perf_counter()-start
d4=[]
for runs,threads in ((1,6),(2,3),(3,2),(6,1)):
    for repeat in range(1,6):
        start=time.perf_counter()
        with ThreadPoolExecutor(max_workers=runs) as pool:
            durations=list(pool.map(lambda i: one_d4(1000+repeat*32+i,threads),range(32)))
        elapsed=time.perf_counter()-start
        d4.append({"repeat":repeat,"runs_at_once":runs,"threads_per_run":threads,"cores":runs*threads,
                   "runs_completed":32,"total_seconds":elapsed,"runs_per_second":32/elapsed,
                   "median_run_wall":statistics.median(durations)})
        print(f"D4 R={runs}, T={threads}, repeat={repeat}: 32 runs in {elapsed:.2f}s ({32/elapsed:.3f} runs/s)",flush=True)
write_csv(OUT/"d4_parallelism.csv",d4)

# D5: no snapshots, then blocking and async I/O, varying latency, interval, and pending cap.
d5=[]
base=["--n",100,"--days",30,"--fixed-days","--initial",10,"--threads",P,"--chunks",P,"--layout","strips","--executor","pool"]
d5+=execute("no_snapshots",base,5,"D5",{"mode":"none","latency_ms":0,"K":0,"Q":0})
for latency in (0,20,100):
    for k in (5,10):
        for mode in ("blocking","async"):
            qs=(1,2) if mode=="async" else (0,)
            for q in qs:
                args=base+["--snapshot-every",k,"--snapshot-mode",mode,"--io-latency",latency]
                if q: args += ["--max-pending-writes",q]
                d5+=execute(f"{mode}_L{latency}_K{k}_Q{q}",args,5,"D5",
                            {"mode":mode,"latency_ms":latency,"K":k,"Q":q})
write_csv(OUT/"d5_io.csv",d5)
print("Saved D2-D5 CSV files.")
