import ctypes, subprocess, tempfile, atexit, shutil
from pathlib import Path
import numpy as np

_tmp=tempfile.TemporaryDirectory(prefix='pulse-lm-qa-')
_so=str(Path(_tmp.name)/'geometry.so')
_cc=shutil.which('cc') or shutil.which('gcc')
if not _cc: raise RuntimeError('A C compiler (cc or gcc) is required')
subprocess.run([_cc,'-O3','-shared','-fPIC',str(Path(__file__).with_name('geometry.c')),'-lm','-o',_so],check=True)
lib=ctypes.CDLL(_so)
D=ctypes.POINTER(ctypes.c_double); I=ctypes.POINTER(ctypes.c_int32); U=ctypes.POINTER(ctypes.c_uint8)
n=ctypes.c_int;f=ctypes.c_double
lib.cylinder_eval.argtypes=[D,n,f,f,f,f,f,f,f,n,D,D,I,n,D]
lib.section_rays.argtypes=[D,n,f,f,f,n,D,D,I]
lib.mesh_intersect.argtypes=[D,n,D,n,D,I,I];lib.mesh_intersect.restype=n
lib.ray_counts.argtypes=[D,n,D,n,I]
lib.raster.argtypes=[D,D,n,n,n,U,D]

def dp(a):return a.ctypes.data_as(D)
def ip(a):return a.ctypes.data_as(I)
def arr(a):return np.ascontiguousarray(a,dtype=np.float64)

def cylinder(T,w,yaw,bumps,hit_pose=-1):
    T=arr(T);bumps=arr(bumps)
    out=np.empty(len(bumps));ids=np.empty(len(bumps),np.int32)
    hits=np.empty(len(T)) if hit_pose>=0 else None
    lib.cylinder_eval(dp(T),len(T),w['hx'],w['hy'],w['hz'],float(yaw),w['off'],w['halfw'],w['R'],
                      len(bumps),dp(bumps),dp(out),ip(ids),hit_pose,dp(hits) if hits is not None else None)
    return out,ids,hits

def section(T,w,planes,angles):
    """Intersect body with constant-X planes, then cast radial rays in each plane."""
    T=arr(T);a=np.radians(angles)
    direction=np.stack([np.cos(a),np.sin(a)],axis=1)
    best=np.full(len(a),1e9);ids=np.full(len(a),-1,np.int32);bps=np.full(len(a),np.nan)
    center=np.array([w['hy'],w['hz']])
    def cross(u,v):return u[...,0]*v[...,1]-u[...,1]*v[...,0]
    for p in planes:
        p=float(p)
        lo=T[:,:,0].min(1);hi=T[:,:,0].max(1)
        cand=np.flatnonzero((lo<=p)&(hi>=p))
        if not len(cand):continue
        Q=T[cand]
        pts=np.zeros((len(Q),2,2));cnt=np.zeros(len(Q),np.int32)
        for e in range(3):
            u=Q[:,e];v=Q[:,(e+1)%3]
            # Half-open classification gives two crossings for a noncoplanar triangle.
            m=(u[:,0]<=p)!=(v[:,0]<=p)
            k=np.flatnonzero(m)
            if not len(k):continue
            t=(p-u[k,0])/(v[k,0]-u[k,0])
            ok=cnt[k]<2;k=k[ok];t=t[ok]
            pts[k,cnt[k]]=u[k,1:]+t[:,None]*(v[k,1:]-u[k,1:])-center
            cnt[k]+=1
        valid=cnt==2
        S=pts[valid,0];E=pts[valid,1]-S;ci=cand[valid]
        if not len(S):continue
        den=cross(direction[None,:,:],E[:,None,:])
        num=cross(S,E)[:,None]
        numq=cross(S[:,None,:],direction[None,:,:])
        with np.errstate(divide='ignore',invalid='ignore'):
            r=num/den;q=numq/den
        ok=(np.abs(den)>1e-12)&(r>=0)&(q>=-1e-9)&(q<=1+1e-9)
        r=np.where(ok,r,1e9)
        k=np.argmin(r,axis=0);d=r[k,np.arange(len(a))]
        m=d<best
        best[m]=d[m];ids[m]=ci[k[m]];bps[m]=p
    return best,ids,bps

def bounds(T):return np.ascontiguousarray(np.concatenate([T.min(1),T.max(1)],axis=1),dtype=np.float64) if len(T) else np.empty((0,6))

def intersect(A,B,BB=None,masks=False):
    A=arr(A);B=arr(B)
    if not len(A) or not len(B):
        return (0,np.zeros(len(B),np.int32),np.zeros(len(A),np.int32)) if masks else 0
    BB=bounds(B) if BB is None else BB
    mb=np.zeros(len(B),np.int32) if masks else None
    ma=np.zeros(len(A),np.int32) if masks else None
    c=lib.mesh_intersect(dp(A),len(A),dp(B),len(B),dp(BB),ip(mb) if masks else None,ip(ma) if masks else None)
    return (c,mb,ma) if masks else c

def inside(P,T):
    P=arr(P);T=arr(T);c=np.zeros(len(P),np.int32)
    lib.ray_counts(dp(P),len(P),dp(T),len(T),ip(c))
    return (c%2)==1

def raster(S,C,w,h):
    S=arr(S);C=arr(C)
    img=np.empty((h,w,3),np.uint8);img[:]=[238,239,241]
    zb=np.full((h,w),-1e9)
    lib.raster(dp(S),dp(C),len(S),w,h,img.ctypes.data_as(U),dp(zb))
    return img,zb
