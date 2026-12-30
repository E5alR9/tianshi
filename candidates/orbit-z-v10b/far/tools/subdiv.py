"""Conforming 1->4 midpoint subdivision of selected body triangles (edge midpoints shared).
usage: subdiv.py in.bin out.bin  (selects triangles penetrating the rest steered sweep, plus neighbours sharing edges, repeated LEVELS)"""
import sys, math, numpy as np
sys.path.insert(0,__file__.rsplit('/',1)[0] or '.')
from fixlib import *
import arch_sweep as A

def penetrating_tris(M, smax=38.0, bump=0.0, thr=-0.0002):
    P=pos(M); I=M['idx'].reshape(-1,3); raw=M['raw']
    g=raw[:,9+1]; 
    sel=np.nonzero(raw[I[:,0],10]==0)[0]
    Tv9,Nv9,Wv9,_,ax=A.load_orbit(__import__('os').environ.get('ORBIT_V9_NEAR','/workspace/tianshi/orbit-z/v9/car9_v9_near.bin'))
    C=dict(W=Wv9,axle=(ax[0],ax[1],ax[2]))
    bad=set()
    for gg in (1,2,3,4):
        cyl=A.wheel_frame(C,gg)
        st=[0.0] if gg>2 else list(np.arange(-smax,smax+1e-9,1.0))
        for sd in st:
            yaw=math.radians(sd)
            for t in sel:
                tri=P[I[t]]
                c=tri.mean(0)
                if abs(c[1]-cyl['hy'])>0.8 or abs(c[0]-cyl['hx'])>0.9: continue
                d=A.clearance(tri[None],np.array(['x']),cyl['hx'],cyl['hy'],cyl['hz']+bump,yaw,cyl['halfw'],cyl['R'])[0]
                if d<thr: bad.add(int(t))
    return bad

def subdivide(M, mark):
    P=pos(M); raw=M['raw']; I=M['idx'].reshape(-1,3)
    # position ids
    pk={}
    pid=np.zeros(len(P),dtype=np.int64)
    for i in range(len(P)):
        k=tuple(np.rint(P[i]*1e4).astype(int)); pid[i]=pk.setdefault(k,len(pk))
    # edges to split: edges of marked triangles
    split_edges=set()
    for t in mark:
        a,b,c=pid[I[t]]
        for u,v in ((a,b),(b,c),(c,a)): split_edges.add((min(u,v),max(u,v)))
    # triangles that touch a split edge get subdivided accordingly (conforming)
    new_raw=[]; new_tris=[]
    base=len(raw)
    mid_cache={}
    def midpoint(i,j):
        key=(min(pid[i],pid[j]),max(pid[i],pid[j]))
        if key in mid_cache: return mid_cache[key]
        r=raw[i].copy()
        pm=(P[i]+P[j])/2
        q=np.rint(pm*1e4).astype('<i2'); r[0:6]=q.view(np.uint8)
        n=raw[i,6:9].view(np.int8).astype(float)+raw[j,6:9].view(np.int8).astype(float)
        L=np.linalg.norm(n)
        if L>1e-6: n=n/L*127
        r[6:9]=np.clip(np.rint(n),-127,127).astype(np.int8).view(np.uint8)
        idx=base+len(new_raw); new_raw.append(r); mid_cache[key]=idx
        return idx
    nsplit=0
    for t,tri in enumerate(I):
        a,b,c=[int(x) for x in tri]
        e_ab=(min(pid[a],pid[b]),max(pid[a],pid[b])) in split_edges
        e_bc=(min(pid[b],pid[c]),max(pid[b],pid[c])) in split_edges
        e_ca=(min(pid[c],pid[a]),max(pid[c],pid[a])) in split_edges
        k=e_ab+e_bc+e_ca
        if k==0:
            new_tris.append((a,b,c)); continue
        nsplit+=1
        mab=midpoint(a,b) if e_ab else None
        mbc=midpoint(b,c) if e_bc else None
        mca=midpoint(c,a) if e_ca else None
        if k==3:
            new_tris += [(a,mab,mca),(mab,b,mbc),(mca,mbc,c),(mab,mbc,mca)]
        elif k==1:
            if e_ab: new_tris += [(a,mab,c),(mab,b,c)]
            elif e_bc: new_tris += [(b,mbc,a),(mbc,c,a)]
            else: new_tris += [(c,mca,b),(mca,a,b)]
        else:
            # two edges split: rotate so the unsplit edge is c-a? handle cases
            if not e_ab:   # split bc, ca
                new_tris += [(c,mca,mbc),(mca,a,mbc),(a,b,mbc)]
            elif not e_bc: # split ab, ca
                new_tris += [(a,mab,mca),(mab,b,mca),(b,c,mca)]
            else:          # split ab, bc
                new_tris += [(b,mbc,mab),(mbc,c,mab),(c,a,mab)]
    raw2=np.concatenate([raw,np.array(new_raw,dtype=np.uint8)]) if new_raw else raw
    M['raw']=raw2; M['idx']=np.array(new_tris,dtype=np.int64).reshape(-1)
    return nsplit, len(new_raw)

if __name__=='__main__':
    src,dst=sys.argv[1],sys.argv[2]
    levels=int(sys.argv[3]) if len(sys.argv)>3 else 1
    M=load(src)
    for lv in range(levels):
        bad=penetrating_tris(M)
        ns,nv=subdivide(M,bad)
        print('level',lv,'penetrating',len(bad),'split tris',ns,'added verts',nv,'total verts',len(M['raw']),flush=True)
    save(M,dst)
