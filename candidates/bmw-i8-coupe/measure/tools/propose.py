#!/usr/bin/env python3
"""Derive engineering-only suspension recommendations from measured envelopes."""
import argparse, json, math
from pathlib import Path
from measure import BASE, write_json, write_csv

ap=argparse.ArgumentParser()
ap.add_argument('--out',type=Path,default=BASE/'data')
a=ap.parse_args()
s=json.loads((a.out/'summary.json').read_text())
axles={}; curve=[]
mass=1560.; distribution={'F':.49,'R':.51}
for ax,name in (('F','front'),('R','rear')):
    geo=min(s[l][ax]['min_compression_mm'] for l in ('near','mid','far'))
    safe=min(s[l][ax]['min_margin_7mm_compression_mm'] for l in ('near','mid','far'))
    hard=math.floor(min(geo-7,safe))
    if hard<=0: raise SystemExit(f'{name}: no positive safe travel; geometry must be repaired')
    engage=math.floor(hard/2)
    # Legacy shared body rise is 72 mm. Include 0 and reduce if needed.
    droop_options=[]
    for l in ('near','mid','far'):
        d=json.loads((a.out/'checkpoints'/f'{l}.json').read_text())
        droop_options += [r['margin_7mm_droop_mm'] for r in d['dynamic'] if r['wheel'][0]==ax]
    droop_margin=max(droop_options)  # most restrictive (least negative)
    droop=-72 if droop_margin<=-72 else int(math.ceil(droop_margin))
    load=mass*9.81*distribution[ax]/2
    axles[ax]=dict(name=name,classification='工程估計',geometric_compression_mm=geo,
                   expanded_7mm_compression_mm=safe,bump_engage_mm=engage,compression_hard_mm=hard,
                   droop_mm=droop,droop_expanded_limit_mm=droop_margin,
                   static_wheel_load_N=round(load,1),bump_force_at_hard_N=round(2.25*load,1),
                   damping_ratio=.2)
    for c in range(hard+1):
        u=max(0.,min(1.,(c-engage)/(hard-engage)))
        force=2.25*load*u*u
        stiffness=2*2.25*load*u/((hard-engage)/1000)
        curve.append(dict(axle=ax,compression_mm=c,bump_force_N=round(force,2),
                          bump_stiffness_N_per_m=round(stiffness,2),classification='工程估計'))
proposal=dict(classification='工程估計；非 BMW 官方懸吊數據，未套用至共用物理',
              basis='所有 near/mid/far、左右輪及取樣轉向角的最差值',
              formula='u = clamp((c-engage)/(hard-engage),0,1); F_bump = 2.25 * static_wheel_load * u^2',
              axles=axles)
write_json(a.out/'proposal.json',proposal)
write_csv(a.out/'bump_stop.csv',curve)
print(json.dumps(proposal,ensure_ascii=False,indent=1))
