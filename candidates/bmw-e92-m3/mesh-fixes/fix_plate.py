#!/usr/bin/env python3
"""Replace front and rear plates with role-28 quads: 8 vertices, 4 triangles total."""
import sys
sys.dont_write_bytecode=True
from meshio import V,run_script,unpack

def fix(c,vs,fs,state):
 if c["role"]!=25:return vs,fs,{}
 if c["name"] not in ("front plate","rear plate"):
  raise ValueError("Unexpected role 25 component: "+c["name"])
 pts=[unpack(v)[:3] for v in vs]
 x0,x1=min(p[0] for p in pts),max(p[0] for p in pts)
 z0,z1=min(p[2] for p in pts),max(p[2] for p in pts)
 front=c["name"]=="front plate"
 # Place the single-sided quad on the original plate's outward surface.
 y=min(p[1] for p in pts) if front else max(p[1] for p in pts)
 ny=-127 if front else 127
 corners=[(x0,z0),(x1,z0),(x1,z1),(x0,z1)]
 uv=[(0,0),(1,0),(1,1),(0,1)] if front else [(1,0),(0,0),(0,1),(1,1)]
 out=[]
 for (x,z),(u,v) in zip(corners,uv):
  # coach.vert decodes role 28: local.xz = aNor.xz * .5 + .5.
  out.append(V.pack(x,y,z,127 if u else -127,ny,127 if v else -127,28,0,0))
 triangles=[(0,1,2),(0,2,3)]
 if not front:triangles=[tuple(reversed(t)) for t in triangles]
 return out,triangles,{"role":28}

if __name__=="__main__":
 run_script(fix,__doc__)
