#!/usr/bin/env python3
"""Add the serial baseline needed to identify the D3 crossover grid size."""
import csv
import re
import subprocess
import tempfile
import time
from pathlib import Path

root=Path(__file__).resolve().parents[1]
binary=root/"build/pandemic"
path=root/"d3_work_units.csv"
with path.open(newline="") as stream:
    reader=csv.DictReader(stream); fields=reader.fieldnames; rows=list(reader)
for n in (50,100,250,500,1000):
    for repeat in range(1,6):
        args=[str(binary),"--n",str(n),"--days","30","--fixed-days","--initial","10",
              "--threads","1","--chunks","1","--layout","strips","--executor","sequential"]
        with tempfile.TemporaryDirectory(prefix="pandemic-d3-seq-") as td:
            start=time.perf_counter()
            p=subprocess.run(args,cwd=td,text=True,capture_output=True)
            wall=time.perf_counter()-start
        if p.returncode: raise SystemExit(p.stderr)
        m=re.search(r"Simulation-only seconds:\s*([0-9.eE+-]+)",p.stdout)
        if not m: raise SystemExit("Missing simulation timer")
        rows.append({"experiment":"D3_executor","label":f"N{n}_sequential","repeat":repeat,
                     "simulation_seconds":float(m.group(1)),"wall_seconds":wall,
                     "threads":1,"N":n,"chunks":1,"layout":"strips","executor":"sequential"})
        print(f"D3 sequential N={n} repeat {repeat}/5: sim={float(m.group(1)):.4f}s",flush=True)
with path.open("w",newline="") as stream:
    writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader();writer.writerows(rows)
print("Added sequential crossover baselines to d3_work_units.csv.")
