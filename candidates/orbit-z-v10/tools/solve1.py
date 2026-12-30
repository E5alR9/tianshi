import sys, math, numpy as np
sys.path.insert(0,__file__.rsplit('/',1)[0] or '.')
from fixlib import *
import arch_sweep as A
src='stage1_floor.bin'
SMAX=38.0; MARGIN=0.003
M=load(src); P=pos(M); raw=M['raw']; I=M['idx'].reshape(-1,3)
mat=raw[:,9].astype(int); grp=raw[:,10].astype(int)
Tv9,Nv9,Wv9,CALv9,axv9=A.load_orbit(__import__('os').environ.get('ORBIT_V9_NEAR','/workspace/tianshi/orbit-z/v9/car9_v9_near.bin'))
Cv9=dict(W=Wv9,axle=(axv9[0],axv9[1],axv9[2]))
POSES=[]
for g in (1,2,3,4):
    cyl=A.wheel_frame(Cv9,g)
    st=[0.0] if g>2 else list(np.arange(-SMAX,SMAX+0.01,1.0))
    for sd in st:
        yw=math.radians(sd); POSES.append((cyl['hx'],cyl['hy'],cyl['hz'],cyl['halfw'],cyl['R'],math.cos(yw),math.sin(yw)))
def inside_any(pts, margin):
    ins=np.zeros(len(pts),dtype=bool)
    for hx,hy,hz,hw,R,co,si in POSES:
        dx=pts[:,0]-hx; dy=pts[:,1]-hy; dz=pts[:,2]-hz
        x=co*dx+si*dy; y=-si*dx+co*dy
        ins |= (np.abs(x)<hw+margin)&(np.hypot(y,dz)<R+margin)
    return ins
body_tri=grp[I[:,0]]==0
body_v=np.unique(I[body_tri]); body_v=body_v[mat[body_v]!=28]
groups={}
for v in body_v:
    groups.setdefault(tuple(np.rint(P[v]*1e4).astype(int)),[]).append(int(v))
members=list(groups.values())
dirs=[]
for adeg in range(0,360,10):
    a=math.radians(adeg); dirs.append(np.array([0.0,math.cos(a),math.sin(a)]))
for adeg in range(0,360,30):
    a=math.radians(adeg); dirs.append(np.array([math.cos(a),math.sin(a),0.0]))
dirs.append(np.array([1.0,0,0])); dirs.append(np.array([-1.0,0,0]))
D=np.array(dirs); STEPS=np.arange(1,161)*0.0005
def best_exit(pts, extra=0.0):
    n=len(pts)
    S=pts[:,None,None,:]+D[None,:,None,:]*STEPS[None,None,:,None]
    ins=inside_any(S.reshape(-1,3), MARGIN+extra).reshape(n,len(D),len(STEPS))
    anyin=ins.any(2)
    last=len(STEPS)-1-np.argmax(ins[:,:,::-1],axis=2)
    exit_k=np.where(anyin,last+1,0)
    ok=exit_k<len(STEPS)
    t=STEPS[np.minimum(exit_k,len(STEPS)-1)]
    Q=pts[:,None,:]+D[None,:,:]*t[:,:,None]
    cost=t.copy()
    cost+=3.0*np.maximum(np.abs(Q[:,:,0])-np.abs(pts[:,None,0]),0)
    cost+=1.5*np.maximum(Q[:,:,2]-pts[:,None,2],0)
    cost+=np.where(Q[:,:,2]<0.0,10.0,0.0)
    cost[~ok]=1e9
    j=np.argmin(cost,1)
    return Q[np.arange(n),j]
reps=np.array([vs[0] for vs in members])
ins=inside_any(P[reps],MARGIN)
Q=best_exit(P[reps[ins]])
for r,q in zip(np.nonzero(ins)[0],Q):
    for v in members[r]: P[v]=q
setpos(M,P); save(M,'stage2_verts.bin')
print('moved', int(ins.sum()))
