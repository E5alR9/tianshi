#!/usr/bin/env python3
"""Read-only format audit for decoded KAIRO S6 TA meshes."""
import sys, struct, json, csv, hashlib
from pathlib import Path
import numpy as np

def parse(path):
    b = Path(path).read_bytes()
    n, c = struct.unpack_from('<II', b, 0)
    if c == 0 or len(b) < 20 + 12*n:
        raise ValueError('invalid mesh length')
    width, rem = divmod(len(b)-20-12*n, c)
    if rem or width not in (2, 4) or c % 3:
        raise ValueError('invalid index encoding')
    raw = np.frombuffer(b, np.uint8, n*12, 20).reshape(n,12)
    p = raw[:,:6].copy().view('<i2').reshape(n,3).astype(np.float64)/10000
    idx = np.frombuffer(b, '<u2' if width == 2 else '<u4', c, 20+12*n).astype(np.int64)
    return dict(b=b, n=n, c=c, ax=list(struct.unpack_from('<fff',b,8)), width=width,
                raw=raw,p=p,idx=idx,m=raw[:,9].astype(int),g=raw[:,10].astype(int),
                normals=raw[:,6:9].copy().view(np.int8).astype(int))

def bb(p):
    return [np.round(p.min(0),4).tolist(),np.round(p.max(0),4).tolist()] if len(p) else None

def counts(a):
    u,c=np.unique(a,return_counts=True)
    return {str(int(k)):int(v) for k,v in zip(u,c)}

def analyze(path, lod):
    M=parse(path); p=M['p']; I=M['idx']; n=M['n']
    bad=(I<0)|(I>=n)
    valid=~bad.reshape(-1,3).any(1)
    F=I.reshape(-1,3)[valid]
    T=p[F]
    cr=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0])
    area=np.linalg.norm(cr,axis=1)/2
    plate=M['m']==28
    pf=plate[F].all(1)
    groups={}
    for g in np.unique(M['g']):
        gm=M['g']==g
        groups[str(int(g))]=dict(vertices=int(gm.sum()),faces=int((M['g'][F[:,0]]==g).sum()),
            bbox=bb(p[gm]),roles=counts(M['m'][gm]))
    pairs=[]
    for g in np.unique(M['g']):
      for m in np.unique(M['m'][M['g']==g]):
        mask=(M['g']==g)&(M['m']==m)
        b=bb(p[mask]); fm=(M['g'][F[:,0]]==g)&(M['m'][F[:,0]]==m)
        pairs.append(dict(lod=lod,group=int(g),role=int(m),vertices=int(mask.sum()),faces=int(fm.sum()),
          degenerate=int((area[fm]<1e-12).sum()),
          **{f'{side}_{axis}_m':b[j][k] for j,side in enumerate(['min','max']) for k,axis in enumerate('xyz')}))
    d=dict(sha256=hashlib.sha256(M['b']).hexdigest(),bytes=len(M['b']),header_hex=M['b'][:20].hex(),
       header_ax=M['ax'],vertices=n,indices=M['c'],index_type='uint32' if M['width']==4 else 'uint16',
       max_index=int(I.max()),indices_above_65535=int((I>65535).sum()),
       unique_vertex_records=len(np.unique(M['raw'],axis=0)),unique_positions=len(np.unique(p,axis=0)),
       triangles=len(I)//3,bad_indices=int(bad.sum()),
       degenerate_faces=int((area<1e-12).sum()),exact_degenerate_faces=int((area==0).sum()),
       zero_normals=int((np.abs(M['normals']).sum(1)==0).sum()),
       role12_vertices=int((M['m']==12).sum()),role12_faces=int((M['m'][F]==12).any(1).sum()),
       unused_vertices=int(n-len(np.unique(F))),
       mixed_group_faces=int((np.ptp(M['g'][F],axis=1)>0).sum()),
       mixed_role_faces=int((np.ptp(M['m'][F],axis=1)>0).sum()),
       roles=counts(M['m']),extra_byte11=counts(M['raw'][:,11]),
       plate_vertices=int(plate.sum()),plate_faces=int(pf.sum()),plate_bbox=bb(p[plate]),
       bbox=bb(p),size=np.round(p.max(0)-p.min(0),4).tolist(),groups=groups)
    return d,pairs

if __name__=='__main__':
    src,out=map(Path,sys.argv[1:3]);out.mkdir(parents=True,exist_ok=True)
    result={};rows=[]
    for lod in ['near','far']:
        d,r=analyze(src/(lod+'.bin'),lod);result[lod]=d;rows+=r
    result['bbox_delta_far_minus_near_mm']=np.round((np.array(result['far']['bbox'])-np.array(result['near']['bbox']))*1000,2).tolist()
    (out/'format.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    with open(out/'groups_roles.csv','w',newline='') as f:
        w=csv.DictWriter(f,lineterminator=chr(10),fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for lod in ['near','far']:
        print(lod,json.dumps({k:v for k,v in result[lod].items() if k!='groups'},ensure_ascii=False))
        for g,v in result[lod]['groups'].items(): print(' group',g,json.dumps(v))
    print('delta',result['bbox_delta_far_minus_near_mm'])
