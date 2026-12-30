
import sys, numpy as np
sys.path.insert(0,'.')
from fixlib import *
src,dst=sys.argv[1],sys.argv[2]
dy=float(sys.argv[3])
M=load(src); P=pos(M); raw=M['raw']
n=0
for side in (-1,1):
    x=P[:,0]*side
    sel=(raw[:,10]==0)&(raw[:,9]==4)&(x>0.75)&(x<0.98)&(P[:,1]<-1.79)&(P[:,1]>-1.87)&(P[:,2]>0.17)&(P[:,2]<0.36)
    P[sel,1]-=dy; n+=int(sel.sum())
# rear left arch rear edge: small rearward move of m1 verts near contact
sel=(raw[:,10]==0)&(P[:,0]<-1.03)&(P[:,0]>-1.09)&(P[:,1]>1.79)&(P[:,1]<1.83)&(P[:,2]>0.30)&(P[:,2]<0.45)
print('rear left',int(sel.sum()), np.round(P[sel],4).tolist())
P[sel,1]+=0.001
setpos(M,P); save(M,dst)
print('front moved',n,'dy',dy)
