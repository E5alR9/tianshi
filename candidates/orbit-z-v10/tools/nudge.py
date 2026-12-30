import sys, numpy as np
sys.path.insert(0,__file__.rsplit('/',1)[0] or '.')
from fixlib import *
src,dst=sys.argv[1],sys.argv[2]
M=load(src); P=pos(M); raw=M['raw']
# left front liner m4 triangles near (-0.87,-1.82,0.24): move their vertices and nearby m4 verts forward by 3 mm
sel=(raw[:,10]==0)&(raw[:,9]==4)&(P[:,0]<-0.75)&(P[:,0]>-0.92)&(P[:,1]<-1.80)&(P[:,1]>-1.86)&(P[:,2]>0.20)&(P[:,2]<0.33)
print('nudge',int(sel.sum()))
P[sel,1]-=0.003
setpos(M,P); save(M,dst)
