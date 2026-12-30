#!/usr/bin/env python3
"""Lossless codec for the engine mesh format used by ORBIT Z v9.
Header: uint32 vertex count, uint32 index count, 3 float32 axle values.
Vertex: int16 xyz / 10000, int8 normal xyz / 127, uint8 role, group, extra.
"""
import struct, sys
from pathlib import Path
import numpy as np

VD=np.dtype([('pos','<i2',(3,)),('nor','i1',(3,)),('role','u1'),('group','u1'),('extra','u1')])

def parse(path):
    b=Path(path).read_bytes()
    if len(b)<20: raise ValueError('short mesh')
    n,c=struct.unpack_from('<II',b,0)
    ax=struct.unpack_from('<fff',b,8)
    if c%3: raise ValueError('index count is not a multiple of 3')
    sizes={20+n*12+c*2:'<u2',20+n*12+c*4:'<u4'}
    if len(b) not in sizes: raise ValueError(f'bad mesh size: {path}: {len(b)}')
    dt=sizes[len(b)]
    v=np.frombuffer(b,dtype=VD,count=n,offset=20).copy()
    idx=np.frombuffer(b,dtype=dt,count=c,offset=20+n*12).copy().reshape(-1,3)
    if idx.size and int(idx.max())>=n: raise ValueError('index out of range')
    return dict(ax=ax,v=v,idx=idx,header=b[:20],index_dtype=dt,p=v['pos'].astype(np.float64)/10000)

def write(path,M):
    v=np.asarray(M['v'],dtype=VD)
    idx=np.asarray(M['idx'])
    header=bytearray(M['header']) if 'header' in M else bytearray(20)
    if 'header' not in M: struct.pack_into('<fff',header,8,*M['ax'])
    struct.pack_into('<II',header,0,len(v),idx.size)
    dt=M.get('index_dtype','<u2')
    if len(v)>65535: dt='<u4'
    Path(path).write_bytes(bytes(header)+v.tobytes()+np.asarray(idx,dtype=dt).tobytes())

if __name__=='__main__':
    import tempfile
    for path in sys.argv[1:]:
        M=parse(path)
        with tempfile.TemporaryDirectory() as d:
            q=Path(d)/'roundtrip.bin';write(q,M)
            assert q.read_bytes()==Path(path).read_bytes()
        v=M['v'];I=M['idx'].astype(int);p=M['p']
        print(path,'roundtrip byte-exact; header',M['ax'],'vertices',len(v),'triangles',len(I))
        print('bounds',p.min(0),p.max(0))
        for g in np.unique(v['group']):
            print('group',int(g))
            for m in np.unique(v['role'][v['group']==g]):
                mask=(v['group']==g)&(v['role']==m)
                pts=p[mask]
                tris=np.sum((v['group'][I[:,0]]==g)&(v['role'][I[:,0]]==m))
                print(' ',int(m),'verts',int(mask.sum()),'tris',int(tris),'lo',pts.min(0).round(4).tolist(),'hi',pts.max(0).round(4).tolist(),'extra',np.unique(v['extra'][mask]).tolist()[:12])
