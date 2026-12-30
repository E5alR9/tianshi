#!/usr/bin/env python3
"""BMW M4 G82 baseline measurement. Read-only for input geometry; no Blender.

Reuses the unchanged arch-report tools/arch_sweep.py (parse_bin, load_orbit,
tyre_cyl, clearance, max_free_compression, run_profile, ackermann).
Usage: /usr/bin/python3 tools/measure_m4.py stock|widebody [--out DIR]
"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')
import sys, json, math, csv, time, hashlib, argparse
from pathlib import Path
sys.dont_write_bytecode = True
import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(HERE))
import arch_sweep as a

MATS = {1:'paint body',2:'tinted glass',3:'black trim',4:'carbon roof/aero',5:'rubber gasket',
6:'brake rotor',7:'forged wheel',8:'LED',9:'tail LED',10:'tire',11:'caliper',12:'FORBIDDEN role 12',
13:'amber lens',14:'lamp housing',15:'projector',16:'inlet mesh',19:'diffuser/underbody',
22:'cabin',25:'mount',26:'reverse lamp',27:'plate frame',28:'registration'}
a.ORBIT_MAT = {k: f'm{k} {v}' for k, v in MATS.items()}

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def write_csv(path, rows):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

def r1(x):
    return None if x is None else round(float(x), 2)

def load(v, lod):
    inp = BASE / v / 'input'
    path = inp / f'{lod}-g82.bin'
    T, N, W, CAL, ax = a.load_orbit(path)
    M = a.parse_bin(path)
    rig = json.loads((inp / 'rig-g82.json').read_text())
    C = dict(T=T, N=N, W=W, CAL=CAL, axle=ax, M=M, rig=rig, car='g82')
    frames = {}
    for w in rig['wheels']:
        g = w['group']
        hx, hy, hz = w['center']
        tv = W[g]
        if len(tv) == 0:
            raise ValueError(f'{v}/{lod}/g{g}: no tyre vertices')
        # Per-wheel rig centre: the binary header stores only one average height.
        c = a.tyre_cyl(tv, hy, hz)
        if abs(c['hx'] - hx) > 0.001:
            raise ValueError(f'{v}/{lod}/g{g}: tyre and rig disagree')
        c.update(hy=float(hy), hz=float(hz))
        frames[g] = c
    return C, frames

# Overlap-based broad phase. The original centroid filter can drop large triangles.
def local_body(C, c):
    T = C['T']
    lo, hi = T.min(1), T.max(1)
    reach = math.hypot(c['R'], c['halfw']) + 0.16
    m = ((hi[:,0] >= c['hx']-reach) & (lo[:,0] <= c['hx']+reach) &
         (hi[:,1] >= c['hy']-reach) & (lo[:,1] <= c['hy']+reach) &
         (hi[:,2] >= c['hz']-0.22-c['R']-0.02) & (lo[:,2] <= c['hz']+0.225+c['R']+0.16))
    return T[m], C['N'][m]

class Probe:
    def __init__(self, T, N, c, deg):
        self.T, self.N, self.c = T, N, c
        self.yaw = math.radians(deg)
        co, si = math.cos(self.yaw), math.sin(self.yaw)
        dx = T[:,:,0]-c['hx']; dy = T[:,:,1]-c['hy']
        X = co*dx + si*dy
        Y = -si*dx + co*dy
        slab = (X.max(1) >= -c['halfw']-1e-9) & (X.min(1) <= c['halfw']+1e-9)
        self.T, self.N = T[slab], N[slab]
        Y = Y[slab]
        self.ymin, self.ymax = Y.min(1), Y.max(1)
        self.zmin, self.zmax = self.T[:,:,2].min(1), self.T[:,:,2].max(1)
        self.cache = {}

    def __call__(self, b):
        key = round(float(b), 6)
        if key in self.cache:
            return self.cache[key]
        c = self.c
        z = c['hz'] + b
        yl = np.maximum(0, np.maximum(self.ymin, -self.ymax))
        zl = np.maximum(0, np.maximum(self.zmin-z, z-self.zmax))
        lb = np.hypot(yl, zl)-c['R']
        # First find intersections or a small positive clearance. If none within
        # 100 mm, fall back to the full set so positive values remain exact.
        for cap in (0.005, 0.03, 0.10, float('inf')):
            m = lb <= cap
            if not m.any():
                continue
            res = a.clearance(self.T[m], self.N[m], c['hx'], c['hy'], z, self.yaw, c['halfw'], c['R'])
            if res[0] < cap or cap == float('inf'):
                # Retry with a wider cap near the boundary to preserve tie order.
                self.cache[key] = res
                return res
        self.cache[key] = (1e9, None, None)
        return self.cache[key]

def angles(c, g, L):
    if g > 2:
        return [0.0], 0.0, 0.0
    inner = math.degrees(abs(a.ackermann(.52, abs(c['hx']), L)))
    outer = math.degrees(abs(a.ackermann(.52, -abs(c['hx']), L)))
    vals = set([0.0])
    for x in [5,10,15,20,25,30,*[math.degrees(q) for q in (.13,.26,.39,.52)], inner, outer]:
        if x <= inner+1e-8:
            vals.update([round(x,4), -round(x,4)])
    return sorted(vals), inner, outer

def static_planes(C, c):
    """Exact plane intersections at three lateral planes; rays from hub centre."""
    rows=[]
    sgn=1 if c['hx']>0 else -1
    outer=c['xhi'] if sgn>0 else c['xlo']
    T=C['T']
    for label, x in [('inner',c['hx']-sgn*c['halfw']*.8),('centre',c['hx']),('outer',outer-sgn*.03)]:
        S=T[(T[:,:,0].min(1)<=x)&(T[:,:,0].max(1)>=x)]
        N=C['N'][(T[:,:,0].min(1)<=x)&(T[:,:,0].max(1)>=x)]
        segments=[]
        for tri in S:
            pts=[]
            for i in range(3):
                p,q=tri[i],tri[(i+1)%3]
                dp,dq=p[0]-x,q[0]-x
                if abs(dp)<1e-12: pts.append(p[1:])
                if dp*dq<0:
                    pts.append((p+(q-p)*(dp/(dp-dq)))[1:])
            if len(pts)>=2:
                arr=np.array(pts)
                d=np.linalg.norm(arr[:,None,:]-arr[None,:,:],axis=2)
                i,j=np.unravel_index(np.argmax(d),d.shape)
                segments.append((arr[i],arr[j]))
            else:
                segments.append((np.array([np.nan,np.nan]),np.array([np.nan,np.nan])))
        if segments:
            A=np.array([s[0] for s in segments]); B=np.array([s[1] for s in segments])
        else:
            A=B=np.zeros((0,2))
        E=B-A; O=np.array([c['hy'],c['hz']]); Q=A-O
        for ang in range(0,181,10):
            t=math.radians(ang); D=np.array([math.cos(t),math.sin(t)])
            # O + r*D = A + u*E
            det = -D[0]*E[:,1] + D[1]*E[:,0]
            with np.errstate(divide='ignore',invalid='ignore'):
                rr=(-Q[:,0]*E[:,1]+Q[:,1]*E[:,0])/det
                uu=(D[0]*Q[:,1]-D[1]*Q[:,0])/det
            ok=(np.abs(det)>1e-14)&(rr>=0)&(uu>=-1e-8)&(uu<=1+1e-8)&(rr<c['R']+.35)
            rec=dict(plane=label,angleDeg=ang,xMm=round(x*1000,2),radiusMm=None,gapMm=None,heightAboveCentreMm=None,part=None)
            if ok.any():
                k=int(np.flatnonzero(ok)[np.argmin(rr[ok])])
                rec.update(radiusMm=r1(rr[k]*1000),gapMm=r1((rr[k]-c['R'])*1000),
                           heightAboveCentreMm=r1(rr[k]*D[1]*1000),part=str(N[k]))
            rows.append(rec)
    return rows

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('variant',choices=['stock','widebody'])
    ap.add_argument('--out',type=Path)
    args=ap.parse_args()
    v=args.variant
    out=args.out or BASE/v/'data'
    out.mkdir(parents=True,exist_ok=True)
    start=time.time()
    result=dict(variant=v,coordinateSystem='engine: +X driver left, -Y forward, +Z up',lods={})
    dyn=[]; stat=[]; planes=[]; droop=[]; env=[]
    for lod in ('near','far'):
        C,F=load(v,lod)
        M=C['M']; I=M['idx'].reshape(-1,3)
        L=F[4]['hy']-F[2]['hy']
        G=M['g'][I[:,0]]; MM=M['m'][I[:,0]]
        cr=np.cross(M['p'][I[:,1]]-M['p'][I[:,0]],M['p'][I[:,2]]-M['p'][I[:,0]])
        inp=BASE/v/'input'
        qa=json.loads((inp/'binary-QA.json').read_text())[lod]
        path=inp/f'{lod}-g82.bin'
        if sha(path)!=qa['sha256']:
            raise ValueError(f'{path}: SHA-256 differs from GPT handoff')
        body=M['p'][(M['g']==0)&np.isin(M['m'],[1])]
        info=dict(file=str(path.relative_to(BASE)),sha256=sha(path),bytes=path.stat().st_size,
                  vertices=len(M['p']),triangles=len(I),indexBytes=qa['indexBytes'],
                  headerAxles=[float(x) for x in M['ax']],
                  fullBounds=[M['p'].min(0).tolist(),M['p'].max(0).tolist()],
                  paintBodyBounds=[body.min(0).tolist(),body.max(0).tolist()],
                  role12Vertices=int((M['m']==12).sum()),
                  unknownMaterials=[int(x) for x in np.unique(M['m']) if int(x) not in MATS],
                  degenerateTriangles=int((~np.any(cr!=0,axis=1)).sum()),
                  groups=sorted(int(x) for x in np.unique(M['g'])),
                  plateVertices=int((M['m']==28).sum()),
                  wheelbaseMm=r1(L*1000),
                  trackFrontMm=r1((abs(F[1]['hx'])+abs(F[2]['hx']))*1000),
                  trackRearMm=r1((abs(F[3]['hx'])+abs(F[4]['hx']))*1000),
                  materials=sorted(int(x) for x in np.unique(M['m'])),wheels={})
        name=f'{v}_{lod}'
        P=dict(T=C['T'],N=C['N'],W=C['W'],CAL=C['CAL'],axle=C['axle'])
        prof={}
        for g in (1,2,3,4):
            c=F[g]; TT=P['T']
            m=((TT[:,:,0].max(1)>=c['xlo']-.002)&(TT[:,:,0].min(1)<=c['xhi']+.002)&
               (np.maximum(TT[:,:,1].min(1)-(c['hy']+c['R']+.36),0)==0)&
               (TT[:,:,1].max(1)>=c['hy']-c['R']-.36)&
               (TT[:,:,2].max(1)>=c['hz']-.10)&(TT[:,:,2].min(1)<=c['hz']+c['R']+.36))
            Q=dict(P); Q['T']=TT[m]; Q['N']=P['N'][m]
            # Crop the measurement-only triangles to the tyre's lateral slab.
            cropped=[]; labels=[]
            for tri,n in zip(Q['T'],Q['N']):
                if tri[:,0].min()>=c['xlo']-.002 and tri[:,0].max()<=c['xhi']+.002:
                    cropped.append(tri[None]); labels.append([n]); continue
                poly=a._clip(a._clip(list(tri),c['xlo']-.002,1),c['xhi']+.002,-1)
                for k in range(1,len(poly)-1):
                    cropped.append(np.array([[poly[0],poly[k],poly[k+1]]])); labels.append([n])
            Q['T']=np.concatenate(cropped) if cropped else np.zeros((0,3,3))
            Q['N']=np.array([x for ll in labels for x in ll])
            a.CARS={name:Q}
            # run_profile loops over all four wheels; run it for this wheel via
            # a filtered version below would duplicate code. Use vectorised
            # equivalent sampling with the original 12-subdivision pattern.
            prof[f'g{g}']=profile_one(Q,c)
        for g in (1,2,3,4):
            c=F[g]
            side='left' if c['hx']>0 else 'right'
            wheel=('F' if g<=2 else 'R')+('L' if c['hx']>0 else 'R')
            T,N=local_body(C,c)
            degs,inner,outer=angles(c,g,L)
            rows=[]
            for row in prof[f'g{g}']:
                for label in ('lip','well'):
                    d=row[label] or {}
                    stat.append(dict(lod=lod,wheel=wheel,group=g,angleDeg=row['angleDeg'],region=label,
                                     radiusMm=d.get('radiusMm'),gapMm=d.get('gapMm'),
                                     heightAboveCentreMm=d.get('heightAboveCentreMm'),part=d.get('part')))
            for row in static_planes(dict(T=T,N=N),c):
                planes.append(dict(lod=lod,wheel=wheel,group=g,**row))
            for deg in degs:
                p=Probe(T,N,c,deg)
                cf=lambda b: p(b)[:2]
                val,lim,limb,rest=a.max_free_compression(cf)
                dr=-80 if rest>=0 else None
                droop_limit=None
                for mm in (range(-1,-81,-1) if rest>=0 else []):
                    d,part,_=p(mm/1000)
                    if d<0:
                        dr=mm+1; droop_limit=part; break
                contact=p(limb if limb is not None and val is not None and val>=0 else 0.0)
                cen=contact[2]
                ang=None if cen is None else round(math.degrees(math.atan2(
                    cen[2]-(c['hz']+(limb or 0)),cen[1]-c['hy'])),1)
                rec=dict(lod=lod,wheel=wheel,group=g,steerDeg=deg,
                         maxCompressionMm=None if val is None else round(val*1000,1),
                         firstContactMm=None if limb is None else round(limb*1000,1),
                         restClearanceMm=r1(rest*1000),
                         limitingPart=lim,limitingTriangleAngleDeg=ang if lim else None,
                         contactCentroidXmm=r1(cen[0]*1000) if lim and cen is not None else None,
                         contactCentroidYmm=r1(cen[1]*1000) if lim and cen is not None else None,
                         contactCentroidZmm=r1(cen[2]*1000) if lim and cen is not None else None,
                         droopMm=dr,droopLimitingPart=droop_limit)
                for mm in (80,116.6,127.4,165,220):
                    key='clearance'+str(mm).replace('.','p')+'Mm'
                    rec[key]=r1(p(mm/1000)[0]*1000)
                dyn.append(rec); rows.append(rec)
                # Axis-aligned spatial envelope of the steered tyre over allowed travel.
                co,si=abs(math.cos(math.radians(deg))),abs(math.sin(math.radians(deg)))
                ex=co*c['halfw']+si*c['R']; ey=si*c['halfw']+co*c['R']
                dmm=c['hz']*1000
                env.append(dict(lod=lod,wheel=wheel,steerDeg=deg,
                    xMinMm=r1((c['hx']-ex)*1000),xMaxMm=r1((c['hx']+ex)*1000),
                    yMinMm=r1((c['hy']-ey)*1000),yMaxMm=r1((c['hy']+ey)*1000),
                    restTopMm=r1(dmm+c['R']*1000),
                    allowedTopMm=None if val is None else r1(dmm+c['R']*1000+val*1000),
                    normalLandingTopMm=r1(dmm+c['R']*1000+116.6),
                    droopMm=dr,droopBottomMm=None if dr is None else r1(dmm-c['R']*1000+dr)))
            # Extended droop test at discrete GPT samples, down to -220 mm.
            for deg in sorted(set([0.0,degs[0],degs[-1]])):
                p=Probe(T,N,c,deg)
                for mm in (-220,-165,-110,-80):
                    d,part,_=p(mm/1000)
                    droop.append(dict(lod=lod,wheel=wheel,steerDeg=deg,bumpMm=mm,
                                      clearanceMm=r1(d*1000),part=part))
            info['wheels'][wheel]=dict(group=g,side=side,
                handoffName=[w['hub'] for w in C['rig']['wheels'] if w['group']==g][0],
                centerMm=[r1(c[k]*1000) for k in ('hx','hy','hz')],
                radiusMm=r1(c['R']*1000),widthMm=r1(2*c['halfw']*1000),
                innerAckermannDeg=round(inner,3),outerAckermannDeg=round(outer,3),
                localBodyTriangles=len(T))
            print(v,lod,wheel,'done',round(time.time()-start,1),'s; limits',
                  [ (r['steerDeg'],r['maxCompressionMm']) for r in rows if abs(r['steerDeg']) in (0,) or r is rows[0] or r is rows[-1]],flush=True)
        result['lods'][lod]=info
        # Incremental checkpoint.
        (out/'measurement.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+chr(10))
        write_csv(out/'dynamic_envelope.csv',dyn)
        write_csv(out/'static_profile.csv',stat)
        write_csv(out/'static_sections.csv',planes)
        write_csv(out/'spatial_envelope.csv',env)
        write_csv(out/'droop_samples.csv',droop)
    print(v,'complete',round(time.time()-start,1),'s',flush=True)

def profile_one(Q,c):
    """Vectorised equivalent of arch_sweep.run_profile for one wheel."""
    T=Q['T']; N=Q['N']
    n=12
    bary=[]
    for i in range(n+1):
        for j in range(n+1-i):
            aa=i/n; bb=j/n
            bary.append([1-aa-bb,aa,bb])
    B=np.array(bary)
    sgn=1 if c['hx']>0 else -1
    outer=c['xlo'] if c['hx']<0 else c['xhi']
    best={label:[[float('inf'),None] for _ in range(19)] for label in ('lip','well')}
    for off in range(0,len(T),200):
        tr=T[off:off+200]
        P=np.einsum('sj,tjk->tsk',B,tr).reshape(-1,3)
        owners=np.repeat(np.arange(off,off+len(tr)),len(B))
        ins=(P[:,0]>=c['xlo']-.002)&(P[:,0]<=c['xhi']+.002)
        r=np.hypot(P[:,1]-c['hy'],P[:,2]-c['hz'])
        keep=ins&(r<c['R']+.35)
        P=P[keep]; r=r[keep]; owners=owners[keep]
        ang=np.degrees(np.arctan2(P[:,2]-c['hz'],P[:,1]-c['hy']))
        for ai,deg in enumerate(range(0,181,10)):
            delta=np.abs((ang-deg+180)%360-180)
            for label in ('lip','well'):
                m=delta<=5
                if label=='lip':
                    m &= sgn*(P[:,0]-outer)>-0.45*2*c['halfw']
                ks=np.flatnonzero(m)
                if len(ks):
                    k=ks[np.argmin(r[ks])]
                    if r[k]<best[label][ai][0]:
                        best[label][ai]=[float(r[k]),dict(radiusMm=round(float(r[k])*1000,1),
                            gapMm=round(float(r[k]-c['R'])*1000,1),
                            heightAboveCentreMm=round(float(P[k,2]-c['hz'])*1000,1),
                            part=str(N[owners[k]]))]
    rows=[]
    for ai,deg in enumerate(range(0,181,10)):
        rows.append(dict(angleDeg=deg,lip=best['lip'][ai][1],well=best['well'][ai][1]))
    return rows

if __name__=='__main__':
    main()
