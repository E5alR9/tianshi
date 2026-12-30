"""Replace the ORBIT Z underbody box (m19, 12 triangles) by a prism whose footprint is
notched locally beside the front wheels so the steered front tyres clear it."""
import sys, math, numpy as np
sys.path.insert(0,__file__.rsplit('/',1)[0] or '.')
from fixlib import *

def box_tris(M):
    P=pos(M); I=M['idx'].reshape(-1,3)
    m=M['raw'][:,9]; g=M['raw'][:,10]
    out=[]
    for t,tri in enumerate(I):
        if g[tri[0]]==0 and m[tri[0]]==19:
            Q=P[tri]
            if np.abs(np.abs(Q[:,0])-0.745).max()<0.002 and Q[:,1].min()>-1.7 and Q[:,1].max()<1.7 and Q[:,2].min()>0.08 and Q[:,2].max()<0.17:
                out.append(t)
    return out

def notch_profile(ys, side_x, depth_x, y_full0, y_full1, y_end0, y_end1):
    """x of left boundary as function of y: side_x outside, depth_x inside [y_full0,y_full1], smooth blend"""
    xs=np.full(len(ys), side_x)
    for i,y in enumerate(ys):
        if y_full0<=y<=y_full1: xs[i]=depth_x
        elif y_end0<y<y_full0:
            t=(y-y_end0)/(y_full0-y_end0); s=t*t*(3-2*t); xs[i]=side_x+(depth_x-side_x)*s
        elif y_full1<y<y_end1:
            t=(y_end1-y)/(y_end1-y_full1); s=t*t*(3-2*t); xs[i]=side_x+(depth_x-side_x)*s
    return xs

def build(src, dst, depth_x=-0.605, y_full0=-1.665, y_full1=-1.115, y_end0=-1.70, y_end1=-1.04, step=0.05):
    M=load(src)
    bt=box_tris(M)
    assert len(bt)==12, len(bt)
    P=pos(M)
    I=M['idx'].reshape(-1,3)
    bv=np.unique(I[bt])
    yF=P[bv][:,1].min(); yR=P[bv][:,1].max(); xS=np.abs(P[bv][:,0]).max()
    zB=P[bv][:,2].min(); zT=P[bv][:,2].max()
    # outline CCW seen from above (+z): start at front-left going to front-right, right side back, rear, left side forward
    ys_left=np.arange(yR, yF-1e-9, -step)
    ys_left=np.unique(np.concatenate([ys_left,[yF,yR,y_end0,y_full0,y_full1,y_end1]]))
    ys_left=ys_left[(ys_left>=yF-1e-9)&(ys_left<=yR+1e-9)]
    ys_left=np.sort(ys_left)[::-1]
    xl=notch_profile(ys_left, -xS, depth_x, y_full0, y_full1, y_end0, y_end1)
    left=[(xl[i], ys_left[i]) for i in range(len(ys_left))]  # from rear to front
    right=[(-x, y) for x,y in left][::-1]  # mirrored, from front to rear
    outline=right + left[1:-1]
    # remove consecutive duplicates
    ol=[]
    for p in outline:
        if not ol or abs(p[0]-ol[-1][0])>1e-9 or abs(p[1]-ol[-1][1])>1e-9: ol.append(p)
    if abs(ol[0][0]-ol[-1][0])<1e-9 and abs(ol[0][1]-ol[-1][1])<1e-9: ol.pop()
    outline=ol
    # ensure CCW
    area=sum(outline[i][0]*outline[(i+1)%len(outline)][1]-outline[(i+1)%len(outline)][0]*outline[i][1] for i in range(len(outline)))
    if area<0: outline=outline[::-1]
    K=len(outline)
    # ear clipping triangulation
    def cross(o,a,b): return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    def in_tri(p,a,b,c):
        d1=cross(a,b,p); d2=cross(b,c,p); d3=cross(c,a,p)
        return (d1>=-1e-12 and d2>=-1e-12 and d3>=-1e-12)
    idx=list(range(K)); faces=[]
    guard=0
    while len(idx)>3 and guard<10000:
        guard+=1
        ear=False
        for ii in range(len(idx)):
            a,b,c=idx[ii-1],idx[ii],idx[(ii+1)%len(idx)]
            if cross(outline[a],outline[b],outline[c])<=1e-12: continue
            if any(in_tri(outline[j],outline[a],outline[b],outline[c]) for j in idx if j not in (a,b,c)): continue
            faces.append((a,b,c)); idx.pop(ii); ear=True; break
        if not ear: raise RuntimeError('ear fail')
    faces.append(tuple(idx))
    # vertices: bottom ring, top ring, plus centroid? use ear faces
    newv=[]; newn=[]; newt=[]
    base=len(P)
    def add(x,y,z,nrm):
        newv.append((x,y,z)); newn.append(nrm); return base+len(newv)-1
    bot=[add(x,y,zB,(0,0,-1)) for x,y in outline]
    top=[add(x,y,zT,(0,0,1)) for x,y in outline]
    tris_new=[]
    for a,b,c in faces:
        tris_new.append((bot[a],bot[c],bot[b]))  # bottom faces down
        tris_new.append((top[a],top[b],top[c]))
    # side walls: separate vertices per edge for flat normals
    for i in range(K):
        j=(i+1)%K
        (x0,y0),(x1,y1)=outline[i],outline[j]
        nx,ny=y1-y0, -(x1-x0); L=math.hypot(nx,ny); nx/=L; ny/=L
        v=[add(x0,y0,zB,(nx,ny,0)), add(x1,y1,zB,(nx,ny,0)), add(x1,y1,zT,(nx,ny,0)), add(x0,y0,zT,(nx,ny,0))]
        tris_new.append((v[0],v[1],v[2])); tris_new.append((v[0],v[2],v[3]))
    # assemble
    raw_new=np.zeros((len(newv),12),dtype=np.uint8)
    q=np.rint(np.array(newv)*10000).astype('<i2')
    raw_new[:,0:6]=q.view(np.uint8).reshape(-1,6)
    nn=np.clip(np.rint(np.array(newn)*127),-127,127).astype(np.int8)
    raw_new[:,6:9]=nn.view(np.uint8).reshape(-1,3)
    raw_new[:,9]=19; raw_new[:,10]=0; raw_new[:,11]=0
    keep=np.ones(len(I),dtype=bool); keep[bt]=False
    I2=np.concatenate([I[keep], np.array(tris_new,dtype=np.int64)])
    M['raw']=np.concatenate([M['raw'],raw_new])
    M['idx']=I2.reshape(-1)
    save(M,dst)
    print('removed',len(bt),'box tris; outline pts',K,'new verts',len(newv),'new tris',len(tris_new),'total verts',len(M['raw']))

if __name__=='__main__':
    build(sys.argv[1], sys.argv[2])
