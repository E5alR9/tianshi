#!/usr/bin/env python3
"""Remove zero-area triangles and only the vertices orphaned by that removal."""
import sys
sys.dont_write_bytecode=True
from meshio import degenerate,run_script

def fix(c,vs,fs,state):
 kept=[f for f in fs if not degenerate(vs,f)]
 if len(kept)==len(fs):return vs,fs,{}
 previously={i for f in fs for i in f}
 now={i for f in kept for i in f}
 keep=[i for i in range(len(vs)) if i in now or i not in previously]
 mapping={old:new for new,old in enumerate(keep)}
 return [vs[i] for i in keep],[tuple(mapping[i] for i in f) for f in kept],{}

if __name__=="__main__":
 run_script(fix,__doc__)
