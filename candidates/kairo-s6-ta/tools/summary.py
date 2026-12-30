#!/usr/bin/env python3
import sys,csv,json
from pathlib import Path
from collections import defaultdict

out=Path(sys.argv[1])
def read(n):
 with open(out/n,newline='') as f:return list(csv.DictReader(f))
groups=defaultdict(list)
for r in read('tire_sweep.csv'):
 r['pair']='tire_body';groups[r['mode'],r['lod'],r['wheel'],r['pair']].append(r)
for r in read('mechanical_sweep.csv'):
 groups[r['mode'],r['lod'],r['wheel'],r['pair']].append(r)
def hit(r):return int(r['triangle_pairs'])>0 or int(r.get('solid_envelope_body_triangles') or 0)>0
rows=[]
for (mode,lod,w,pair),v in groups.items():
 base=[r for r in v if r['spin_deg']=='0']
 rest=next(r for r in base if float(r['travel_mm'])==0 and float(r['rack_rad'])==0)
 comp=[r for r in base if float(r['travel_mm'])>=0]
 droop=[r for r in base if float(r['travel_mm'])<0]
 low=min(v,key=lambda r:float(r['distance_mm']))
 # First sampled compression at which any tested steering angle hits.
 first=next((t for t in sorted(set(float(r['travel_mm']) for r in comp)) if any(hit(r) for r in comp if float(r['travel_mm'])==t)),None)
 rows.append(dict(mode=mode,lod=lod,wheel=w,pair=pair,total_tests=len(v),collision_tests=sum(map(hit,v)),
 rest_triangle_pairs=int(rest['triangle_pairs']),rest_distance_mm=float(rest['distance_mm']),
 rest_roles=rest['hit_roles'],rest_x_m=rest['location_x_m'],rest_y_m=rest['location_y_m'],rest_z_m=rest['location_z_m'],
 compression_tests=len(comp),compression_collisions=sum(map(hit,comp)),
 droop_tests=len(droop),droop_collisions=sum(map(hit,droop)),
 first_compression_collision_mm='' if first is None else first,
 max_triangle_pairs=max(int(r['triangle_pairs']) for r in v),
 minimum_distance_mm=float(low['distance_mm']),minimum_rack_rad=low['rack_rad'],
 minimum_travel_mm=low['travel_mm'],minimum_x_m=low['location_x_m'],minimum_y_m=low['location_y_m'],minimum_z_m=low['location_z_m']))
with open(out/'sweep_summary.csv','w',newline='') as f:
 wr=csv.DictWriter(f,lineterminator=chr(10),fieldnames=list(rows[0]));wr.writeheader();wr.writerows(rows)
print('wrote sweep_summary.csv',len(rows))
