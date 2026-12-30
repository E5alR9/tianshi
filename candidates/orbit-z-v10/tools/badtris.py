import sys, math, numpy as np
sys.path.insert(0,__file__.rsplit('/',1)[0] or '.')
import arch_sweep as A
f=sys.argv[1]
T,N,W,CAL,ax=A.load_orbit(f)
C=dict(W=W,axle=(ax[0],ax[1],ax[2]))
for g in (1,2,3,4):
  cyl=A.wheel_frame(C,g)
  yaws=[0.0] if g>2 else list(np.radians(np.arange(-38,38.01,1)))
  rows=[]
  for j,t in enumerate(T):
    worst=1e9; wy=0
    for yw in yaws:
        d=A.clearance(t[None],N[j:j+1],cyl['hx'],cyl['hy'],cyl['hz'],yw,cyl['halfw'],cyl['R'])[0]
        if d<worst: worst=d; wy=yw
    if worst<-0.0003:
        e=max(np.linalg.norm(t[a]-t[b]) for a,b in ((0,1),(1,2),(2,0)))
        rows.append((worst,j,e,wy))
  print('g',g,'bad',len(rows))
  for worst,j,e,wy in sorted(rows)[:60]:
    print('  %.1f tri %d edge %.3f yaw %.0f %s %s'%(worst*1000,j,e,math.degrees(wy),N[j],np.round(T[j],3).tolist()))
