#!/usr/bin/env python3
"""Calculate reference gaps from manually read pixel landmarks; no image download needed."""
import csv,hashlib
from pathlib import Path
D=Path(__file__).resolve().parents[1]/'data'
BMW='https://newsroom.bmwgroup.com/emea/uk-presskit--the-new-bmw-m3-coupe/'
DRAW='https://getoutlines.com/blueprints/23047/2010-bmw-m3-coupe-e92-coupe-blueprints'
rows=[]
# Manual landmarks in original image pixels, y increases downward.
items=[
 ('BMW P0039864',BMW,'front',2450,800,1280,1310,1708,(18*25.4+2*245*.4),10),
 ('BMW P0039864',BMW,'rear',800,2450,1304,1322,1705,(18*25.4+2*265*.4),10),
 ('GetOutlines 2010',DRAW,'front',80,338,76,83,'',(18*25.4+2*245*.4),22),
 ('GetOutlines 2010',DRAW,'rear',338,80,76,83,'',(18*25.4+2*265*.4),22),
]
for src,url,axle,x,other,lip,tyre,bottom,diam,err in items:
 scale=2761/abs(other-x)
 gap=tyre-lip
 local=diam/(bottom-tyre) if bottom!='' else None
 rows.append(dict(source=src,url=url,axle=axle,measure_x_px=x,other_wheel_center_x_px=other,
  arch_inner_lip_y_px=lip,tyre_top_y_px=tyre,tyre_bottom_y_px=bottom,gap_px=gap,
  wheelbase_scale_mm_per_px=f'{scale:.3f}',gap_mm=f'{gap*scale:.1f}',
  local_tyre_scale_gap_mm='' if local is None else f'{gap*local:.1f}',
  estimated_uncertainty_mm=err,classification='工程估計（影像人工量測）'))
with (D/'reference_arch_gaps.csv').open('w',newline='',encoding='utf-8') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator=chr(10));w.writeheader();w.writerows(rows)
for r in rows:print(r['source'],r['axle'],r['gap_px'],r['wheelbase_scale_mm_per_px'],r['gap_mm'],r['local_tyre_scale_gap_mm'])
