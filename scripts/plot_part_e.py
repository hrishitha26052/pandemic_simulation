#!/usr/bin/env python3
import csv, statistics
from collections import defaultdict

def read(path):
    with open(path,newline="") as f:return list(csv.DictReader(f))
def draw(path,title,xlabel,ylabel,series,xmax=None,ymax=None):
    W,H,L,R,T,B=1000,650,90,30,65,85; pw,ph=W-L-R,H-T-B
    xs=[x for pts in series.values() for x,y in pts]; ys=[y for pts in series.values() for x,y in pts]
    xmax=max(xmax or (max(xs) if xs else 1),1e-9); ymax=max(ymax or (max(ys) if ys else 1),1e-9)
    colors=["#2563eb","#dc2626","#059669","#9333ea","#ea580c","#0891b2","#4b5563","#be123c"]
    z=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}"><rect width="100%" height="100%" fill="white"/>',
       f'<text x="{W/2}" y="32" text-anchor="middle" font-family="Arial" font-size="21">{title}</text>']
    for i in range(6):
        y=T+ph*i/5; x=L+pw*i/5
        z += [f'<line x1="{L}" y1="{y}" x2="{W-R}" y2="{y}" stroke="#ddd"/>',
              f'<text x="{L-8}" y="{y+4}" text-anchor="end" font-family="Arial" font-size="11">{ymax*(1-i/5):.3g}</text>',
              f'<line x1="{x}" y1="{T}" x2="{x}" y2="{T+ph}" stroke="#eee"/>',
              f'<text x="{x}" y="{T+ph+18}" text-anchor="middle" font-family="Arial" font-size="11">{xmax*i/5:.3g}</text>']
    z += [f'<line x1="{L}" y1="{T+ph}" x2="{W-R}" y2="{T+ph}" stroke="#222"/>',
          f'<line x1="{L}" y1="{T}" x2="{L}" y2="{T+ph}" stroke="#222"/>',
          f'<text x="{W/2}" y="{H-20}" text-anchor="middle" font-family="Arial" font-size="14">{xlabel}</text>',
          f'<text transform="translate(22 {H/2}) rotate(-90)" text-anchor="middle" font-family="Arial" font-size="14">{ylabel}</text>']
    for j,(label,pts) in enumerate(series.items()):
        col=colors[j%len(colors)]; coords=[(L+x/xmax*pw,T+ph-y/ymax*ph) for x,y in pts]
        if coords:
            z.append(f'<polyline fill="none" stroke="{col}" stroke-width="2.3" points="{" ".join(f"{x:.1f},{y:.1f}" for x,y in coords)}"/>')
        x0=L+(j//12)*245; y0=T+ph+38+(j%12)*15
        z += [f'<line x1="{x0}" y1="{y0-4}" x2="{x0+20}" y2="{y0-4}" stroke="{col}" stroke-width="3"/>',
              f'<text x="{x0+25}" y="{y0}" font-family="Arial" font-size="11">{label}</text>']
    z.append('</svg>');open(path,'w').write('\n'.join(z))

rows=read("part_e_timeseries.csv"); summary=read("part_e_summary.csv")
groups=defaultdict(list)
for r in summary: groups[r["scenario"]].append(r)
with open("part_e_aggregate.csv","w",newline="") as f:
    w=csv.writer(f)
    w.writerow(["scenario","runs","mean_peak_fraction","sd_peak_fraction","mean_peak_day","sd_peak_day","mean_total_infected","sd_total_infected","mean_deaths","sd_deaths","mean_days","sd_days"])
    for name,rs in sorted(groups.items()):
        vals=[[float(r[k]) for r in rs] for k in ("peak_fraction","peak_day","total_infected","total_deaths","days")]
        def mean(v): return statistics.mean(v)
        def sd(v): return statistics.stdev(v) if len(v)>1 else 0.0
        w.writerow([name,len(rs),*[item for v in vals for item in (mean(v),sd(v))]])
def mean_series(scenarios,field):
    seeds=defaultdict(lambda:defaultdict(dict))
    for r in rows:
        if r["scenario"] in scenarios:seeds[r["scenario"]][int(r["seed"])][int(r["day"])]=float(r[field])
    result={}
    for name,byseed in seeds.items():
        end=max(max(d) for d in byseed.values()); pts=[]
        for day in range(end+1):
            vals=[d.get(day,d[max(d)]) for d in byseed.values()]
            pts.append((day,statistics.mean(vals)))
        result[name.replace("intervention_","")]=(pts)
    return result
# Default S/I/R/D mean curves over ten seeds, plus a standard homogeneous SIR approximation.
curves=mean_series({"beta_0.08"},"I")
default={s:defaultdict(dict) for s in ("S","I","R","D")}
for state in default:
    for r in rows:
        if r["scenario"]=="beta_0.08":default[state][int(r["seed"])][int(r["day"])]=float(r[state])
md=max(max(d) for d in default["I"].values()); pop=500*500
sir={k:[] for k in ("SIR S","SIR I","SIR R","SIR D")}
S,I,R,D=pop-10,10,0,0
for day in range(md+1):
    for k,v in zip(sir,(S,I,R,D)):sir[k].append((day,v))
    inf=0.08*8*S*I/pop; rec=(0.99/7)*I; death=(0.01/7)*I
    S-=inf;I+=inf-rec-death;R+=rec;D+=death
with open("part_e_sir.csv","w",newline="") as f:
    w=csv.writer(f);w.writerow(["day","S","I","R","D"])
    for day in range(md+1):w.writerow([day,*[sir[k][day][1] for k in ("SIR S","SIR I","SIR R","SIR D")]])
series={}
for state in default:
    pts=[]
    for day in range(md+1):
        vals=[d.get(day,d[max(d)]) for d in default[state].values()]
        pts.append((day,statistics.mean(vals)))
    series[state]=(pts)
series.update(sir)
draw("part_e_default_sir.svg","Default grid model (10-seed mean) vs homogeneous SIR","Day","People",series,md,pop)
def peak_plot(prefix,xfield,file,title,xlabel):
    vals=defaultdict(list)
    for r in summary:
        if r["scenario"].startswith(prefix):vals[float(r[xfield])].append(float(r["peak_fraction"]))
    ser={f"{x:g}":[(x,statistics.mean(v))] for x,v in sorted(vals.items())}
    draw(file,title,xlabel,"Mean peak infected fraction",ser,max(vals) if vals else 1,max((max(v) for v in vals.values()),default=1)*1.1)
peak_plot("beta_","beta","part_e_beta.svg","Transmission probability vs epidemic peak","β")
peak_plot("vaccine_","vaccinated","part_e_vaccination.svg","Vaccination fraction vs epidemic peak","Vaccinated fraction v")
inter=mean_series({"intervention_none","intervention_masks","intervention_lockdown","intervention_masks_lockdown"},"I")
draw("part_e_interventions.svg","Masks and lockdown: mean infected population","Day","Infected people",inter)
print("Created four Part E SVG graphs.")
