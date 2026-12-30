"""Max allowed compression (from model rest pose, 1 mm steps) vs steer, and rest penetration.
usage: envelope.py file.bin [smax=38]"""
import sys, math, json, numpy as np
sys.path.insert(0,__file__.rsplit('/',1)[0] or '.')
import arch_sweep as A
f=sys.argv[1]; SMAX=float(sys.argv[2]) if len(sys.argv)>2 else 38.0
M=A.parse_bin(f); I=M['idx'].reshape(-1,3); G=M['g'][I[:,0]]; MM=M['m'][I[:,0]]
sel=np.nonzero(G==0)[0]; T=M['p'][I[sel]]; N=np.array(['m%d'%m for m in MM[sel]])
Tv9,Nv9,Wv9,_,ax=A.load_orbit(__import__('os').environ.get('ORBIT_V9_NEAR','/workspace/tianshi/orbit-z/v9/car9_v9_near.bin'))
C=dict(W=Wv9,axle=(ax[0],ax[1],ax[2]))
res={}
for g in (1,2,3,4):
    cyl=A.wheel_frame(C,g)
    steers=[0.0] if g>2 else [0,5,10,15,20,25,30,35.07,38.0]
    rows=[]
    for sd in steers:
        for sgn in ((1,-1) if (g<=2 and sd>0) else (1,)):
            yaw=math.radians(sd*sgn)
            best=None; lim=None
            for b in np.arange(0,0.2251,0.001):
                d,p,c=A.clearance(T,N,cyl['hx'],cyl['hy'],cyl['hz']+b,yaw,cyl['halfw'],cyl['R'])
                if b==0: rest=d
                if d< -1e-6:
                    best=round((b-0.001)*1000,1); lim=(p, None if c is None else np.round(c,3).tolist()); break
            rows.append(dict(steer=sd*sgn, restClearMm=round(rest*1000,2), maxCompressionMm=best if best is not None else '>=225', limiting=lim))
    res[g]=rows
    print('g',g)
    for r in rows: print('   ',r)
