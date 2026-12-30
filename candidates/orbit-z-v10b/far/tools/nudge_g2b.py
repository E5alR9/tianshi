
import sys, numpy as np
sys.path.insert(0,'.')
from fixlib import *
M=load('f12.bin'); P=pos(M)
t=np.array([1.0494,-1.809,0.5026])
sel=np.linalg.norm(P-t,axis=1)<0.0003
print('sel',np.nonzero(sel)[0].tolist(), np.round(P[sel],4).tolist())
P[sel,1]-=0.0015
setpos(M,P); save(M,'f13.bin')
