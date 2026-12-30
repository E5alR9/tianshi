"""Move inner wheel-well body vertices inboard of the steered front-tyre swept envelope.
usage: inboard_fix.py in.bin out.bin [margin=0.004]"""
import sys, math, numpy as np
sys.path.insert(0,__file__.rsplit('/',1)[0] or '.')
from fixlib import *
import arch_sweep as A
src,dst=sys.argv[1],sys.argv[2]
MARGIN=float(sys.argv[3]) if len(sys.argv)>3 else 0.004
M=load(src); P=pos(M); I=M['idx'].reshape(-1,3); raw=M['raw']
mat=raw[:,9]; grp=raw[:,10]
Tv9,Nv9,Wv9,_,ax=A.load_orbit(__import__('os').environ.get('ORBIT_V9_NEAR','/workspace/tianshi/orbit-z/v9/car9_v9_near.bin'))
C=dict(W=Wv9,axle=(ax[0],ax[1],ax[2]))
body_v=np.unique(I[grp[I[:,0]]==0]); body_v=body_v[mat[body_v]!=28]
# sample swept surface points of tyre (outer cylinder surface + caps not needed: use solid via grid)
def swept_points(cyl):
    hw,R=cyl['halfw'],cyl['R']
    us=np.linspace(-hw,hw,25)
    aa=np.linspace(0,2*math.pi,240,endpoint=False)
    rr=np.linspace(R*0.55,R,8)
    RR,AA=np.meshgrid(rr,aa)
    base=np.concatenate([np.stack([np.full(RR.size,u),RR.ravel()*np.cos(AA).ravel(),RR.ravel()*np.sin(AA).ravel()],1) for u in us])
    Q=[]
    for sd in np.arange(-38,38.01,0.5):
        yw=math.radians(sd); co,si=math.cos(yw),math.sin(yw)
        X=cyl['hx']+co*base[:,0]-si*base[:,1]; Y=cyl['hy']+si*base[:,0]+co*base[:,1]; Z=cyl['hz']+base[:,2]
        Q.append(np.stack([X,Y,Z],1))
    return np.concatenate(Q)

moved=0; maxmove=0
for g in (1,2):
    cyl=A.wheel_frame(C,g)
    Q=swept_points(cyl)
    side = -1 if cyl['hx']<0 else 1   # left wheel negative x
    # candidate body verts: inboard side of this wheel, behind hub area
    for v in body_v:
        p=P[v]
        xl=p[0]*(-side)  # left-convention x (negative)
        if not (-0.80 < xl < -0.45): continue
        if not (cyl['hy']+0.02 < p[1] < cyl['hy']+0.40): continue
        if not (0.50 < p[2] < 0.82): continue
        # swept points near this (y,z)
        m=(np.abs(Q[:,1]-p[1])<0.012)&(np.abs(Q[:,2]-p[2])<0.012)
        if not m.any(): continue
        inner = (Q[m,0]*(-side)).max()   # innermost in left convention (largest)
        req = inner + MARGIN
        if xl < req:
            newx = req * (-side)
            d=abs(newx-p[0]); maxmove=max(maxmove,d)
            P[v,0]=newx; moved+=1
print('moved',moved,'max move mm',round(maxmove*1000,1))
setpos(M,P); save(M,dst)
