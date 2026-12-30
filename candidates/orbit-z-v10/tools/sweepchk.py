"""Fast check: body triangles vs tyre cylinders over steer angles at a given bump.
usage: sweepchk.py file.bin [smax=38] [bump=0] [step=1.0]"""
import sys, math, time, numpy as np
sys.path.insert(0,__file__.rsplit('/',1)[0] or '.')
import arch_sweep as A
f=sys.argv[1]
SMAX=float(sys.argv[2]) if len(sys.argv)>2 else 38.0
BUMP=float(sys.argv[3]) if len(sys.argv)>3 else 0.0
STEP=float(sys.argv[4]) if len(sys.argv)>4 else 1.0
M=A.parse_bin(f)
I=M['idx'].reshape(-1,3); G=M['g'][I[:,0]]; MM=M['m'][I[:,0]]
sel=np.nonzero(G==0)[0]
T=M['p'][I[sel]]
Tv9,Nv9,Wv9,_,ax=A.load_orbit(__import__('os').environ.get('ORBIT_V9_NEAR','/workspace/tianshi/orbit-z/v9/car9_v9_near.bin'))
C=dict(W=Wv9,axle=(ax[0],ax[1],ax[2]))
out={}
for g in (1,2,3,4):
    cyl=A.wheel_frame(C,g)
    st=[0.0] if g>2 else list(np.arange(-SMAX,SMAX+1e-9,STEP))+[SMAX,-SMAX]
    worst=1e9; info=None; nb=0; badset=set()
    for sd in st:
        yaw=math.radians(sd)
        d,p,c=A.clearance(T,np.array(['m%d'%m for m in MM[sel]]),cyl['hx'],cyl['hy'],cyl['hz']+BUMP,yaw,cyl['halfw'],cyl['R'])
        if d<worst: worst=d; info=(round(sd,2),p,None if c is None else np.round(c,3).tolist())
    out[g]=(worst,info)
    print(f,'g',g,'bump %.0fmm'%(BUMP*1000),'worst clearance %.2f mm'%(worst*1000),info)
