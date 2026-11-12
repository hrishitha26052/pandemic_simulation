#!/usr/bin/env python3
import csv, statistics
from collections import defaultdict
def read(p):
    with open(p,newline="") as f:return list(csv.DictReader(f))
def median_map(rows,key,value):
    g=defaultdict(list)
    for r in rows:g[key(r)].append(float(r[value]))
    return {k:statistics.median(v) for k,v in g.items()}
def draw(path,title,xlabel,ylabel,series,xmax=None,ymax=None):
    W,H,L,R,T,B=900,560,82,28,55,75;pw,ph=W-L-R,H-T-B
    xs=[x for pts in series.values() for x,y in pts];ys=[y for pts in series.values() for x,y in pts]
    xmax=max(xmax or max(xs or [1]),1e-9);ymax=max(ymax or max(ys or [1]),1e-9)
    colors=["#2563eb","#dc2626","#059669","#9333ea","#ea580c","#0891b2","#4b5563","#be123c"]
    z=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}"><rect width="100%" height="100%" fill="white"/>',f'<text x="{W/2}" y="32" text-anchor="middle" font-family="Arial" font-size="20">{title}</text>']
    for i in range(6):
        y=T+ph*i/5;x=L+pw*i/5
        z += [f'<line x1="{L}" y1="{y}" x2="{W-R}" y2="{y}" stroke="#ddd"/>',f'<text x="{L-7}" y="{y+4}" text-anchor="end" font-family="Arial" font-size="11">{ymax*(1-i/5):.3g}</text>',f'<line x1="{x}" y1="{T}" x2="{x}" y2="{T+ph}" stroke="#eee"/>',f'<text x="{x}" y="{T+ph+17}" text-anchor="middle" font-family="Arial" font-size="11">{xmax*i/5:.3g}</text>']
    z += [f'<line x1="{L}" y1="{T+ph}" x2="{W-R}" y2="{T+ph}" stroke="#222"/>',f'<line x1="{L}" y1="{T}" x2="{L}" y2="{T+ph}" stroke="#222"/>']
    for j,(label,pts) in enumerate(series.items()):
        c=colors[j%len(colors)];co=[(L+x/xmax*pw,T+ph-y/ymax*ph) for x,y in pts]
        if co:z.append(f'<polyline fill="none" stroke="{c}" stroke-width="2.4" points="{" ".join(f"{x:.1f},{y:.1f}" for x,y in co)}"/>')
        for x,y in co:z.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="{c}"/>')
        x0=L+(j//12)*235;y0=T+ph+35+(j%12)*15
        z += [f'<line x1="{x0}" y1="{y0-4}" x2="{x0+18}" y2="{y0-4}" stroke="{c}" stroke-width="3"/>',f'<text x="{x0+24}" y="{y0}" font-family="Arial" font-size="11">{label}</text>']
    z += [f'<text x="{W/2}" y="{H-18}" text-anchor="middle" font-family="Arial" font-size="14">{xlabel}</text>',f'<text transform="translate(20 {H/2}) rotate(-90)" text-anchor="middle" font-family="Arial" font-size="14">{ylabel}</text>','</svg>']
    open(path,'w').write('\n'.join(z))
# D2 weak scaling: equal cells/thread; efficiency normalized to single thread.
d2=read("d2_weak_scaling.csv")
m=median_map(d2,lambda r:int(r["threads"]),"simulation_seconds");base=m[min(m)]
eff=[(t,base/v) for t,v in sorted(m.items())]
draw("d2_weak_efficiency.svg","D2 Weak Scaling Efficiency","Threads","Efficiency",{"Measured":eff,"Ideal":[(t,1) for t in m]},max(m),1.05)
# D3 chunk count.
d3=read("d3_work_units.csv")
chunks=[r for r in d3 if r["experiment"]=="D3_chunks"]
mc=median_map(chunks,lambda r:int(r["chunks"]),"simulation_seconds")
draw("d3_chunks.svg","D3 Chunk Count vs Simulation Time","Chunks (C)","Median simulation seconds",{"Strips":sorted(mc.items())},max(mc),max(mc.values())*1.1)
# Layout comparison.
layout=[r for r in d3 if r["experiment"]=="D3_layout"]
ml=median_map(layout,lambda r:r["layout"],"simulation_seconds")
draw("d3_layouts.svg","D3 Grid Layout Comparison","Layout index (see legend)","Median simulation seconds",
     {k:[(i+1,v)] for i,(k,v) in enumerate(sorted(ml.items()))},len(ml),max(ml.values())*1.1)
# Executor crossover over grid sizes.
ex=[r for r in d3 if r["experiment"]=="D3_executor"]
me=median_map(ex,lambda r:(int(r["N"]),r["executor"]),"simulation_seconds")
series=defaultdict(list)
for (n,e),v in sorted(me.items()):series[e].append((n,v))
draw("d3_executor_crossover.svg","D3 Thread-per-day vs Thread Pool","Grid size N","Median simulation seconds",dict(series),1000,max(me.values())*1.1)
# D4 runs per second.
d4=read("d4_parallelism.csv")
md4=median_map(d4,lambda r:int(r["runs_at_once"]),"runs_per_second")
draw("d4_runs_per_second.svg","D4 Parallelism Within Runs vs Across Runs","Concurrent runs R","Runs per second",
     {"Measured":sorted(md4.items())},max(md4),max(md4.values())*1.1)
# D5: compare asynchronous vs blocking at the largest simulated latency.
d5=read("d5_io.csv")
sel=[r for r in d5 if int(r["latency_ms"])==100]
groups=defaultdict(list)
for r in sel:groups[f'{r["mode"]} K{r["K"]} Q{r["Q"]}'].append(float(r["wall_seconds"]))
series={k:[(i+1,statistics.median(v))] for i,(k,v) in enumerate(sorted(groups.items()))}
draw("d5_io_latency.svg","D5 Snapshot I/O at 100 ms per write","Configuration index (see legend)","Median total wall seconds",series,max(len(series),1),max((statistics.median(v) for v in groups.values()),default=1)*1.1)
print("Created D2-D5 SVG graphs.")
