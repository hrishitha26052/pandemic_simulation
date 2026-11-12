#!/usr/bin/env python3
"""Render report-ready PNG charts from generated experiment CSV files."""
import csv
import statistics
from collections import defaultdict
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "report_figures"
OUT.mkdir(exist_ok=True)
FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"
BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
COLORS = ["#2563eb", "#dc2626", "#059669", "#9333ea", "#ea580c", "#0891b2", "#4b5563"]

def read(name):
    with (ROOT / name).open(newline="") as f:
        return list(csv.DictReader(f))

def font(size=20, bold=False):
    return ImageFont.truetype(BOLD if bold else FONT, size)

def chart(filename, title, xlabel, ylabel, series, xmax=None, ymax=None, yformat=".2g"):
    W, H = 1400, 850
    left, right, top, bottom = 120, 60, 100, 175
    pw, ph = W-left-right, H-top-bottom
    allx = [x for pts in series.values() for x, _ in pts]
    ally = [y for pts in series.values() for _, y in pts]
    xmax = max(xmax if xmax is not None else max(allx or [1]), 1e-9)
    ymax = max(ymax if ymax is not None else max(ally or [1]), 1e-9)
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    d.text((W//2, 30), title, fill="#172033", font=font(30, True), anchor="ma")
    for i in range(6):
        frac = i/5
        y = top + int(frac*ph)
        val = ymax*(1-frac)
        d.line((left,y,W-right,y),fill="#d8dee8",width=2)
        d.text((left-14,y),format(val,yformat),fill="#344054",font=font(17),anchor="rm")
        x = left + int(frac*pw)
        d.line((x,top,x,top+ph),fill="#edf0f5",width=1)
        d.text((x,top+ph+14),format(xmax*frac,".3g"),fill="#344054",font=font(16),anchor="ma")
    d.line((left,top+ph,W-right,top+ph),fill="#344054",width=3)
    d.line((left,top,left,top+ph),fill="#344054",width=3)
    d.text((left+pw//2,H-45),xlabel,fill="#172033",font=font(20),anchor="ma")
    # Draw y-axis title rotated to keep the plot area broad and readable.
    label = Image.new("RGBA",(500,44),(255,255,255,0))
    ImageDraw.Draw(label).text((250,22),ylabel,fill="#172033",font=font(20),anchor="mm")
    im.alpha_composite(label.rotate(90,expand=True),(12,top+ph//2-250)) if im.mode=="RGBA" else None
    if im.mode != "RGBA":
        rotated=label.rotate(90,expand=True)
        im.paste(rotated,(12,top+ph//2-250),rotated)
    for idx,(name,pts) in enumerate(series.items()):
        color=COLORS[idx%len(COLORS)]
        coords=[]
        for x,y in pts:
            px=left+x/xmax*pw
            py=top+(1-y/ymax)*ph
            coords.append((int(px),int(py)))
        if len(coords)>1:
            d.line(coords,fill=color,width=4,joint="curve")
        for x,y in coords:
            d.ellipse((x-5,y-5,x+5,y+5),fill=color,outline="white",width=1)
        col=idx%3; row=idx//3
        lx=left+col*390; ly=H-125+row*32
        d.line((lx,ly,lx+36,ly),fill=color,width=5)
        d.text((lx+48,ly),name,fill="#172033",font=font(17),anchor="lm")
    im.save(OUT/filename,optimize=True)

def mean_groups(rows, group_key, x_key, y_key):
    values=defaultdict(list)
    for row in rows:
        values[(row[group_key],float(row[x_key]))].append(float(row[y_key]))
    out=defaultdict(list)
    for (name,x),ys in sorted(values.items()): out[name].append((x,statistics.mean(ys)))
    return dict(out)

# D1 strong scaling: three views of the same repeated measurements.
d1=read("d1_strong_scaling_loop.csv")
threads=[int(r["threads"]) for r in d1]
for name,key,ylabel in (("d1_speedup.png","speedup","Speedup"),
                        ("d1_efficiency.png","efficiency","Efficiency"),
                        ("d1_karp_flatt.png","karp_flatt","Karp-Flatt fraction")):
    data=[(int(r["threads"]),float(r[key])) for r in d1 if r.get(key)]
    chart(name,"D1 Strong Scaling "+ylabel,"Threads",ylabel,{ylabel:data},max(threads),max(y for _,y in data)*1.12)

# D2 weak scaling.
d2=read("d2_weak_scaling.csv")
med={t:statistics.median(float(r["simulation_seconds"]) for r in d2 if int(r["threads"])==t)
     for t in sorted({int(r["threads"]) for r in d2})}
base=med[min(med)]
eff=[(t,base/v) for t,v in sorted(med.items())]
chart("d2_weak_efficiency.png","D2 Weak Scaling Efficiency","Threads","Efficiency",
      {"Measured":eff,"Ideal": [(x,1.0) for x,_ in eff]},max(med),1.1)

# D3 task granularity, layout and executor crossover.
d3=read("d3_work_units.csv")
chunks=defaultdict(list)
for r in d3:
    if r["experiment"]=="D3_chunks": chunks[int(r["chunks"])].append(float(r["simulation_seconds"]))
chunkpts=sorted((x,statistics.median(y)) for x,y in chunks.items())
chart("d3_chunks.png","D3 Chunk Count and Runtime","Chunks C","Median simulation seconds",
      {"Row strips":chunkpts},max(x for x,_ in chunkpts),max(y for _,y in chunkpts)*1.1)
layouts=defaultdict(list)
for r in d3:
    if r["experiment"]=="D3_layout": layouts[r["layout"]].append(float(r["simulation_seconds"]))
layoutpts=[(i+1,statistics.median(layouts[k])) for i,k in enumerate(sorted(layouts))]
chart("d3_layouts.png","D3 Grid Layout Comparison","Layout index","Median simulation seconds",
      {k:[(i+1,statistics.median(v))] for i,(k,v) in enumerate(sorted(layouts.items()))},
      len(layouts),max(y for _,y in layoutpts)*1.1)
cross=defaultdict(list)
for r in d3:
    if r["experiment"]=="D3_executor": cross[(r["executor"],int(r["N"]))].append(float(r["simulation_seconds"]))
crossseries=defaultdict(list)
for (executor,n),vs in sorted(cross.items()): crossseries[executor].append((n,statistics.median(vs)))
chart("d3_executor.png","D3 Thread-per-day and Pool Crossover","Grid width N","Median simulation seconds",
      dict(crossseries),1000,max(v for pts in crossseries.values() for _,v in pts)*1.1)

# D4 independent runs.
d4=read("d4_parallelism.csv")
groups=defaultdict(list)
for r in d4: groups[int(r["runs_at_once"])].append(float(r["runs_per_second"]))
chart("d4_throughput.png","D4 Parallelism Within Runs vs Across Runs","Concurrent runs R","Median runs per second",
      {"Measured":sorted((x,statistics.median(v)) for x,v in groups.items())},
      max(groups),max(statistics.median(v) for v in groups.values())*1.15)

# D5 simulated I/O delay. Each category is shown as a point; the legend identifies Q/K.
d5=[r for r in read("d5_io.csv") if int(r["latency_ms"])==100]
d5groups=defaultdict(list)
for r in d5: d5groups[f'{r["mode"]} K{r["K"]} Q{r["Q"]}'].append(float(r["wall_seconds"]))
d5series={label:[(i+1,statistics.median(vals))] for i,(label,vals) in enumerate(sorted(d5groups.items()))}
chart("d5_io.png","D5 Snapshot I/O at 100 ms per Write","Configuration index","Median total wall seconds",
      d5series,max(len(d5series),1),max(statistics.median(v) for v in d5groups.values())*1.15)

# E1 and the SIR comparison.
ts=read("part_e_timeseries.csv")
default=[r for r in ts if r["scenario"]=="beta_0.08"]
byday=defaultdict(lambda:defaultdict(list))
for r in default:
    day=int(r["day"])
    for state in ("S","I","R","D"): byday[state][day].append(float(r[state]))
state_series={state:[(day,statistics.mean(vals)) for day,vals in sorted(days.items())]
              for state,days in byday.items()}
chart("e1_default.png","E1 Default Susceptible and Recovered (10-seed mean)","Day","People",
      {k:state_series[k] for k in ("S","R")},
      max(d for days in byday.values() for d in days),max(max(statistics.mean(byday[k][d]) for d in byday[k]) for k in ("S","R"))*1.08)
chart("e1_cases_deaths.png","E1 Default Infected and Dead (10-seed mean)","Day","People",
      {k:state_series[k] for k in ("I","D")},
      max(d for days in byday.values() for d in days),max(max(statistics.mean(byday[k][d]) for d in byday[k]) for k in ("I","D"))*1.12)
infected=state_series["I"]
sirrows=read("part_e_sir.csv") if (ROOT/"part_e_sir.csv").exists() else []
if sirrows:
    chart("e5_sir.png","E5 Grid and Homogeneous SIR Infections","Day","Infected people",
          {"Grid mean":infected,"SIR approximation":[(int(r["day"]),float(r["I"])) for r in sirrows]},
          max(x for x,_ in infected),max(max(y for _,y in infected),max(float(r["I"]) for r in sirrows))*1.08)

# E2 and E3 mean peak fractions.
summary=read("part_e_summary.csv")
for prefix,xkey,filename,title,xlabel in (("beta_","beta","e2_beta.png","E2 Transmission and Peak","Beta"),
                                           ("vaccine_","vaccinated","e3_vaccination.png","E3 Vaccination and Peak","Vaccinated fraction v")):
    vals=defaultdict(list)
    for r in summary:
        if r["scenario"].startswith(prefix): vals[float(r[xkey])].append(float(r["peak_fraction"]))
    pts=sorted((x,statistics.mean(v)) for x,v in vals.items())
    chart(filename,title,xlabel,"Mean peak infected fraction",{"10-seed mean":pts},
          max(x for x,_ in pts),max(y for _,y in pts)*1.12)

# E4 mean infected trajectories for intervention settings.
inter=[r for r in ts if r["scenario"].startswith("intervention_")]
ivals=defaultdict(lambda:defaultdict(list))
for r in inter: ivals[r["scenario"]][int(r["day"])].append(float(r["I"]))
iseries={name.replace("intervention_",""):[(day,statistics.mean(v)) for day,v in sorted(ds.items())]
         for name,ds in ivals.items()}
chart("e4_interventions.png","E4 Masks and Lockdown (10-seed mean)","Day","Infected people",
      iseries,max(d for ds in ivals.values() for d in ds),max(max(statistics.mean(v) for v in ds.values()) for ds in ivals.values())*1.08)
print(f"Wrote report PNG figures to {OUT}")
