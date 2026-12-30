#!/usr/bin/env python3
"""Classify role 12 under the corrected 2026-12-30 14:01 acceptance rule."""
import sys, csv
sys.dont_write_bytecode=True
from pathlib import Path
import numpy as np
from format_check import parse, bb
from components import components

src,out=map(Path,sys.argv[1:3])
rows=[]
for lod in ['near','far']:
 M=parse(src/(lod+'.bin'));F=M['idx'].reshape(-1,3);C=components(M)
 for c in sorted(set(C[M['m'][F[:,0]]==12].tolist())):
  fs=np.flatnonzero(C==c);vs=np.unique(F[fs]);g=int(M['g'][vs[0]])
  b=bb(M['p'][vs]);p=M['p'][vs]
  if 1<=g<=4:
   part='rotating wheel part';status='defect';action='use the most common existing material of this rim; never glowing roles 9 or 13'
  elif 5<=g<=8:
   part={5:'front right caliper',6:'front left caliper',7:'rear right caliper',8:'rear left caliper'}[g]
   status='allowed';action='preserve'
  elif g==0 and b[1][1]<-2.2 and b[1][2]<.2:
   part='fixed front lower accent ('+('left' if p[:,0].mean()>0 else 'right')+')'
   status='allowed';action='preserve'
  elif g==0:
   part='fixed body';status='allowed';action='preserve'
  else:
   part='unknown group';status='review';action='review'
  rows.append(dict(lod=lod,group=g,component=c,part=part,vertices=len(vs),faces=len(fs),
   rotating=int(1<=g<=4),status=status,action=action,
   **{f'{side}_{a}_m':b[j][k] for j,side in enumerate(['min','max']) for k,a in enumerate('xyz')}))
 if not rows:raise RuntimeError('No role 12 found')
with open(out/'role12_breakdown.csv','w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator=chr(10));w.writeheader();w.writerows(rows)
for r in rows:print(r['lod'],r['group'],r['part'],r['vertices'],r['faces'],r['status'])
