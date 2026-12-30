import struct, math, numpy as np, sys
sys.path.insert(0,__file__.rsplit('/',1)[0] or '.')
import arch_sweep as A

def load(path):
    b=open(path,'rb').read()
    n,c=struct.unpack_from('<II',b,0)
    wide = len(b)==20+n*12+c*4
    raw=np.frombuffer(b,dtype=np.uint8,count=n*12,offset=20).reshape(n,12).copy()
    idx=np.frombuffer(b,dtype='<u4' if wide else '<u2',count=c,offset=20+n*12).astype(np.int64).copy()
    return dict(b=b,n=n,c=c,wide=wide,raw=raw,idx=idx,header=b[:20])

def pos(M):
    return M['raw'][:,0:6].copy().view('<i2').reshape(-1,3).astype(np.float64)/10000

def setpos(M,P):
    q=np.clip(np.rint(P*10000),-32767,32767).astype('<i2')
    M['raw'][:,0:6]=q.view(np.uint8).reshape(-1,6)

def save(M,path):
    n=len(M['raw']); idx=M['idx']
    wide=M['wide']
    out=bytearray(M['header'])
    struct.pack_into('<II',out,0,n,len(idx))
    out+=M['raw'].tobytes()
    out+=idx.astype('<u4' if wide else '<u2').tobytes()
    open(path,'wb').write(bytes(out))

class Swept:
    """Union of tyre cylinders over steer angles at rest (bump=0), for one wheel."""
    def __init__(self, cyl, steers_deg, margin=0.0):
        self.cyl=cyl; self.margin=margin
        self.yaws=[math.radians(s) for s in steers_deg]
    def inside_depth(self, pts):
        """returns max penetration depth (positive inside) over poses, and the pose index"""
        c=self.cyl; R=c['R']+self.margin; hw=c['halfw']
        best=np.full(len(pts),-1e9); bp=np.zeros(len(pts),dtype=int)
        for k,yw in enumerate(self.yaws):
            d=pts-np.array([c['hx'],c['hy'],c['hz']])
            co,si=math.cos(yw),math.sin(yw)
            x=co*d[:,0]+si*d[:,1]; y=-si*d[:,0]+co*d[:,1]
            r=np.hypot(y,d[:,2])
            depth=np.minimum(R-r, hw-np.abs(x))
            m=depth>best; best[m]=depth[m]; bp[m]=k
        return best,bp
