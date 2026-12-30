#!/usr/bin/env python3
"""Connected components of delivered meshes; the binary has no semantic part names."""
import sys, csv
from pathlib import Path
import numpy as np
from format_check import parse, bb

def components(M):
    n=M['n'];F=M['idx'].reshape(-1,3)
    parent=list(range(n))
    def root(a):
        while parent[a]!=a:
            parent[a]=parent[parent[a]];a=parent[a]
        return a
    def union(a,b):
        a=root(a);b=root(b)
        if a!=b:parent[b]=a
    seen={}
    for i,v in enumerate(M['raw']):
        k=v[:6].tobytes()+v[9:11].tobytes()
        if k in seen:union(i,seen[k])
        else:seen[k]=i
    for a,b,c in F.tolist():
        union(a,b);union(a,c)
    roots=np.array([root(i) for i in range(n)])
    _,inv=np.unique(roots[F[:,0]],return_inverse=True)
    return inv

if __name__=='__main__':
 src,out=map(Path,sys.argv[1:3]);out.mkdir(parents=True,exist_ok=True)
 rows=[]
 for lod in ['near','far']:
  M=parse(src/(lod+'.bin'));F=M['idx'].reshape(-1,3);C=components(M)
  for c in range(int(C.max())+1):
   fs=np.flatnonzero(C==c);vs=np.unique(F[fs]);b=bb(M['p'][vs])
   rows.append(dict(lod=lod,component=c,group=int(M['g'][vs[0]]),role=int(M['m'][vs[0]]),faces=len(fs),
    **{f'{side}_{axis}_m':b[j][k] for j,side in enumerate(['min','max']) for k,axis in enumerate('xyz')}))
 with open(out/'components.csv','w',newline='') as f:
  w=csv.DictWriter(f,lineterminator=chr(10),fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 print('components', {l:sum(r['lod']==l for r in rows) for l in ['near','far']})
