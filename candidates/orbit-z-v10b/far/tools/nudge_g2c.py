
import sys, numpy as np
sys.path.insert(0,'.')
from fixlib import *
M=load('f13.bin'); P=pos(M)
for t in ([1.0152,-1.7843,0.574],[1.0115,-1.8267,0.4821]):
    sel=np.linalg.norm(P-np.array(t),axis=1)<0.0003
    print(t, np.nonzero(sel)[0].tolist())
    P[sel,1]-=0.0015
setpos(M,P); save(M,'f14.bin')
