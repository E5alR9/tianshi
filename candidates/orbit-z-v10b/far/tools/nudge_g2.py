
import sys, numpy as np
sys.path.insert(0,'.')
from fixlib import *
M=load('f10.bin'); P=pos(M)
# right front arch edge verts of residual triangles and welded copies
targets=[np.array([1.0471,-1.8306,0.4043]), np.array([1.029,-1.8344,0.4262]), np.array([1.0376,-1.8316,0.4232])]
sel=np.zeros(len(P),bool)
for t in targets:
    sel |= np.linalg.norm(P-t,axis=1)<0.0003
print('sel',int(sel.sum()), np.round(P[sel],4).tolist())
P[sel,1]-=0.0015
setpos(M,P); save(M,'f12.bin')
