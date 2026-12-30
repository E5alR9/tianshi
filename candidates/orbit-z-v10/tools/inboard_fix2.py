"""Inboard relief: inner-side front wheel-well body vertices are moved inboard to clear the
steered tyre envelope by MARGIN, with smooth falloff to neighbours.
usage: inboard_fix2.py in.bin out.bin [margin]"""
import sys, math, numpy as np
sys.path.insert(0,__file__.rsplit('/',1)[0] or '.')
from fixlib import *
import arch_sweep as A
src,dst=sys.argv[1],sys.argv[2]
MARGIN=float(sys.argv[3]) if len(sys.argv)>3 else 0.010
M=load(src); P=pos(M); I=M['idx'].reshape(-1,3); raw=M['raw']
mat=raw[:,9]; grp=raw[:,10]
Tv9,Nv9,Wv9,_,ax=A.load_orbit(__import__('os').environ.get('ORBIT_V9_NEAR','/workspace/tianshi/orbit-z/v9/car9_v9_near.bin'))
C=dict(W=Wv9,axle=(ax[0],ax[1],ax[2]))
body_v=np.unique(I[grp[I[:,0]]==0]); body_v=body_v[(mat[body_v]!=28)]
CELL=0.005
def envelope(cyl, side):
    hw,R=cyl['halfw'],cyl['R']
    us=np.linspace(-hw,hw,31); aa=np.linspace(0,2*math.pi,240,endpoint=False); rr=np.linspace(R*0.5,R,8)
    RR,AA=np.meshgrid(rr,aa)
    base=np.concatenate([np.stack([np.full(RR.size,u),RR.ravel()*np.cos(AA).ravel(),RR.ravel()*np.sin(AA).ravel()],1) for u in us])
    env={}
    for sd in np.arange(-38,38.01,0.5):
        yw=math.radians(sd); co,si=math.cos(yw),math.sin(yw)
        X=(cyl['hx']+co*base[:,0]-si*base[:,1])*(-side); Y=cyl['hy']+si*base[:,0]+co*base[:,1]; Z=cyl['hz']+base[:,2]
        iy=np.floor(Y/CELL).astype(int); iz=np.floor(Z/CELL).astype(int)
        for a,b,x in zip(iy,iz,X):
            k=(a,b)
            if x>env.get(k,-9): env[k]=x
    return env
total=0; maxmove=0
for g in (1,2):
    cyl=A.wheel_frame(C,g)
    side=-1 if cyl['hx']<0 else 1
    env=envelope(cyl, side)
    reg=[]
    for v in body_v:
        p=P[v]; xl=p[0]*(-side)
        if (-0.90 < xl < -0.45) and (cyl['hy']+0.0 < p[1] < cyl['hy']+0.42) and (0.50 < p[2] < 0.84):
            reg.append(v)
    reg=np.array(reg)
    req=np.zeros(len(reg))
    for i,v in enumerate(reg):
        p=P[v]
        iy=int(math.floor(p[1]/CELL)); iz=int(math.floor(p[2]/CELL))
        best=-9
        for dy in range(-3,4):
            for dz in range(-3,4):
                best=max(best, env.get((iy+dy,iz+dz),-9))
        if best<-8: continue
        xl=p[0]*(-side)
        req[i]=max(0.0, best+MARGIN-xl)
    RP=P[reg]
    shift=req.copy()
    for i in range(len(reg)):
        d=np.linalg.norm(RP-RP[i],axis=1)
        w=np.clip(1-d/0.05,0,1)
        shift[i]=max(shift[i], np.max(req*w))
    for i,v in enumerate(reg):
        if shift[i]>1e-6:
            P[v,0]+= shift[i]*(-side)
            total+=1; maxmove=max(maxmove,shift[i])
    print('g',g,'region',len(reg),'need',int((req>0).sum()),flush=True)
print('moved',total,'max mm',round(maxmove*1000,1))
setpos(M,P); save(M,dst)
