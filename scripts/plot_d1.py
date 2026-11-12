#!/usr/bin/env python3
import csv
rows=list(csv.DictReader(open("d1_strong_scaling_loop.csv",newline="")))
times={int(r["threads"]):float(r["median_seconds"]) for r in rows}
base=times[min(times)]
with open("d1_metrics.csv","w",newline="") as f:
    w=csv.writer(f);w.writerow(["threads","median_seconds","speedup","efficiency","karp_flatt"])
    for p,t in sorted(times.items()):
        s=base/t; e=s/p; k="" if p==1 else (1/s-1/p)/(1-1/p)
        w.writerow([p,t,f"{s:.6f}",f"{e:.6f}",f"{k:.6f}" if k!="" else ""])
series={"Speedup":[(p,base/t) for p,t in sorted(times.items())],
        "Ideal speedup":[(p,float(p)) for p in sorted(times)],
        "Efficiency":[(p,base/t/p) for p,t in sorted(times.items())],
        "Ideal efficiency":[(p,1.0) for p in sorted(times)]}
W,H,L,R,T,B=900,560,80,30,55,70;pw,ph=W-L-R,H-T-B
colors=["#2563eb","#6b7280","#dc2626","#059669"]
xmax=max(times);ymax=max(max(y for x,y in pts) for pts in series.values())*1.08
z=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}"><rect width="100%" height="100%" fill="white"/>',
'<text x="450" y="30" text-anchor="middle" font-family="Arial" font-size="20">D1 Strong Scaling: Speedup and Efficiency</text>']
for i in range(6):
 y=T+ph*i/5; val=ymax*(1-i/5);x=L+pw*i/5; xv=xmax*i/5
 z += [f'<line x1="{L}" y1="{y}" x2="{W-R}" y2="{y}" stroke="#ddd"/>',f'<text x="{L-7}" y="{y+4}" text-anchor="end" font-family="Arial" font-size="11">{val:.2f}</text>',
       f'<line x1="{x}" y1="{T}" x2="{x}" y2="{T+ph}" stroke="#eee"/>',f'<text x="{x}" y="{T+ph+18}" text-anchor="middle" font-family="Arial" font-size="11">{xv:.1f}</text>']
for j,(name,pts) in enumerate(series.items()):
 coords=[(L+x/xmax*pw,T+ph-y/ymax*ph) for x,y in pts]
 z.append(f'<polyline fill="none" stroke="{colors[j]}" stroke-width="2.4" points="{" ".join(f"{x:.1f},{y:.1f}" for x,y in coords)}"/>')
 for x,y in coords:z.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{colors[j]}"/>')
 z += [f'<line x1="{L}" y1="{T+ph}" x2="{W-R}" y2="{T+ph}" stroke="#222"/>',f'<line x1="{L}" y1="{T}" x2="{L}" y2="{T+ph}" stroke="#222"/>']
for j,name in enumerate(series):
 x=L+j*190;y=H-25
 z += [f'<line x1="{x}" y1="{y-4}" x2="{x+18}" y2="{y-4}" stroke="{colors[j]}" stroke-width="3"/>',f'<text x="{x+24}" y="{y}" font-family="Arial" font-size="12">{name}</text>']
z += ['<text x="450" y="535" text-anchor="middle" font-family="Arial" font-size="14">Threads</text>',
      '<text transform="translate(20 280) rotate(-90)" text-anchor="middle" font-family="Arial" font-size="14">Ratio</text>','</svg>']
open("d1_speedup_efficiency.svg","w").write("\n".join(z))
print("Wrote d1_metrics.csv and d1_speedup_efficiency.svg.")
