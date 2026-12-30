"""Outer silhouette change v9 -> v10 and arch crown change.
Outer silhouette: for side view, rasterize body triangles in (y,z) at 2 mm and take max |x| per cell;
for front/rear view rasterize (x,z) and take min/max y; for top view (x,y) take max z.
Also arch crown: highest body point over the tyre top region, and crown radial clearance."""
import sys, math, numpy as np
sys.path.insert(0,__file__.rsplit('/',1)[0] or '.')
from fixlib import *
def body(f):
    M=load(f); P=pos(M); I=M['idx'].reshape(-1,3); raw=M['raw']
    sel=raw[I[:,0],10]==0
    return P[I[sel]], raw
def samples(T, n=6):
    pts=[]
    for i in range(n+1):
        for j in range(n+1-i):
            a=i/n; b=j/n
            pts.append(T[:,0]+a*(T[:,1]-T[:,0])+b*(T[:,2]-T[:,0]))
    return np.concatenate(pts)
def grid_env(S, ax_a, ax_b, val, mode, cell=0.002):
    ia=np.floor(S[:,ax_a]/cell).astype(int); ib=np.floor(S[:,ax_b]/cell).astype(int)
    key=(ia-ia.min())*(ib.max()-ib.min()+1)+(ib-ib.min())
    order=np.lexsort((val if mode=='max' else -val, key))
    k=key[order]; v=val[order]
    last=np.r_[k[1:]!=k[:-1], True]
    return dict(zip(k[last].tolist(), v[last].tolist()))
A0,_=body(sys.argv[1]); A1,_=body(sys.argv[2])
S0=samples(A0); S1=samples(A1)
res={}
for name,a,b,val,mode in [('side_maxAbsX',1,2,None,'max'),('front_minY',0,2,1,'min'),('rear_maxY',0,2,1,'max'),('top_maxZ',0,1,2,'max')]:
    if name=='side_maxAbsX':
        e0=grid_env(S0,a,b,np.abs(S0[:,0]),'max'); e1=grid_env(S1,a,b,np.abs(S1[:,0]),'max')
    else:
        e0=grid_env(S0,a,b,S0[:,val],mode); e1=grid_env(S1,a,b,S1[:,val],mode)
    diffs=[]
    for k in set(e0)|set(e1):
        if k in e0 and k in e1: diffs.append(abs(e1[k]-e0[k]))
    diffs=np.array(diffs)
    res[name]=(round(diffs.max()*1000,2), int((diffs>0.0005).sum()), len(diffs))
    print(name,'max change mm',round(diffs.max()*1000,2),'cells changed >0.5mm',int((diffs>0.0005).sum()),'of',len(diffs))
# crown: body points within tyre width, near top of wheel (angle 70..110 deg)
for g,hy,xl,xh in [('FL',-1.446,-1.0741,-0.7828),('RL',1.436,-1.1111,-0.8198)]:
    out=[]
    for S in (A0,A1):
        V=S.reshape(-1,3)
        m=(V[:,0]>xl)&(V[:,0]<xh)&(np.abs(V[:,1]-hy)<0.08)&(V[:,2]>0.372+0.30)
        # crown height = min z of body above hub within +-80mm of hub y? use min radial distance in 70..110
        ang=np.degrees(np.arctan2(V[:,2]-0.372, V[:,1]-hy))
        mm=(V[:,0]>xl)&(V[:,0]<xh)&(ang>70)&(ang<110)
        r=np.hypot(V[mm,1]-hy,V[mm,2]-0.372)
        out.append((round(r.min()*1000-373.7,1), round(V[mm][np.argmin(r),2]*1000,1)))
    print('crown',g,'v9 clearance/z mm',out[0],'v10',out[1])
