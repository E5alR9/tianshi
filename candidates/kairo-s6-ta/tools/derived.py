#!/usr/bin/env python3
"""Regenerate arch travel and comparison data; preserve recorded previous generic sweep."""
import csv,sys
from pathlib import Path
D=Path(sys.argv[1])
def read(n):
 with open(D/n,newline='') as f:return list(csv.DictReader(f))
def write(n,rows):
 with open(D/n,'w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator=chr(10));w.writeheader();w.writerows(rows)
# Overall comparison with previous committed results.
previous={r['pair']:r for r in read('sweep_comparison.csv') if r['mode']=='previous_generic'}
def hit(r):return int(r['triangle_pairs'])>0 or int(r.get('solid_envelope_body_triangles') or 0)>0
comp=[]
for mode in ['previous_generic','rigid','classic']:
 for pair,fn in [('tire_body','tire_sweep.csv'),('rotating_rim_body','mechanical_sweep.csv'),('caliper_body','mechanical_sweep.csv'),('rotating_wheel_caliper','mechanical_sweep.csv')]:
  if mode=='previous_generic':
   comp.append(previous[pair]);continue
  data=[r for r in read(fn) if r['mode']==mode]
  data=[r for r in data if r.get('pair','tire_body')==pair]
  comp.append(dict(mode=mode,pair=pair,tests=len(data),collisions=sum(map(hit,data)),
    collision_percent=round(100*sum(map(hit,data))/len(data),2),
    summed_triangle_pairs=sum(int(r['triangle_pairs']) for r in data),
    minimum_distance_mm=min(float(r['distance_mm']) for r in data)))
write('sweep_comparison.csv',comp)

# Dynamic upper-arch gap by subtracting vertical travel from static nearest upper hit.
arch=[]
ranges=read('travel_ranges.csv')
for r in read('arches.csv'):
 if r['car']!='KAIRO S6 TA':continue
 axle='front' if int(r['group'])<=2 else 'rear'
 for lim in ranges:
  if lim['axle']!=axle:continue
  gap=float(r['top_center_any_mm'])
  arch.append(dict(mode=lim['mode'],lod=r['lod'],wheel=r['wheel'],
   static_top_gap_mm=gap,max_droop_mm=lim['min_mm'],max_compression_mm=lim['max_mm'],
   top_gap_at_max_droop_mm=round(gap-float(lim['min_mm']),2),
   top_gap_at_max_compression_mm=round(gap-float(lim['max_mm']),2),
   compression_exceeding_top_gap_mm=round(max(0,float(lim['max_mm'])-gap),2)))
write('arch_travel.csv',arch)
