#!/usr/bin/env python3
"""Measure static and continuous vertical tyre envelopes for BMW i8 GLBs.
Read-only with respect to input geometry. Results are checkpointed per LOD."""
import argparse, csv, ctypes, json, math, os, subprocess, tempfile, time
from pathlib import Path
import numpy as np
from glb_io import load, sha, LODS

BASE = Path(__file__).resolve().parent.parent
LO, HI = -.220, .225
MARGIN = .007
RACKS = sorted(set([0.] + [s*v for s in (-1,1) for v in (.04,.08,.12,.16,.20,.24,.28,.32,.36,.40,.44,.48,.52)]))
NOMINAL = {'F': (.3515,.195), 'R': (.35075,.215)}

def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + '\n')
    os.replace(tmp, path)

def write_csv(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)

def arr(a):
    return np.ascontiguousarray(a, dtype=np.float64)

DP = ctypes.POINTER(ctypes.c_double)
IP = ctypes.POINTER(ctypes.c_int)
def ptr(a):
    return a.ctypes.data_as(DP if a.dtype == np.float64 else IP)

class Kernel:
    def __init__(self, tmp):
        lib = Path(tmp)/'cyl.so'
        subprocess.run(['cc','-O3','-shared','-fPIC',str(BASE/'tools/cyl.c'),'-lm','-o',str(lib)],check=True)
        self.l = ctypes.CDLL(str(lib))
        self.l.radial_clearance.restype = ctypes.c_double

    def intervals(self,T,h,yaw,lo,hi,R):
        out = np.empty((len(T),2),np.float64)
        contact = np.empty((len(T),2,3),np.float64)
        self.l.intervals(len(T),ptr(T),ptr(arr(h)),ctypes.c_double(yaw),ctypes.c_double(lo),
                         ctypes.c_double(hi),ctypes.c_double(R),ptr(out),ptr(contact))
        return out, contact

    def radial(self,T,h,yaw,lo,hi,R):
        i=ctypes.c_int(-1)
        d=self.l.radial_clearance(len(T),ptr(T),ptr(arr(h)),ctypes.c_double(yaw),ctypes.c_double(lo),
                                  ctypes.c_double(hi),ctypes.c_double(R),ctypes.byref(i))
        return (None if d>1e20 else float(d)), int(i.value)

    def rays(self,T,h,planes,angles):
        planes=arr(planes); angles=arr(angles); n=len(angles)
        d=np.empty(n); idx=np.empty(n,np.int32); pi=np.empty(n,np.int32)
        self.l.rays(len(T),ptr(T),ptr(arr(h)),len(planes),ptr(planes),n,ptr(angles),ptr(d),ptr(idx),ptr(pi))
        return d,idx,pi

    def projected(self,T,h,sign,angles):
        angles=arr(angles);n=len(angles)
        d=np.empty(n);idx=np.empty(n,np.int32)
        self.l.projected(len(T),ptr(T),ptr(arr(h)),ctypes.c_double(sign),n,ptr(angles),ptr(d),ptr(idx))
        return d,idx

    def nearest(self,T,p):
        i=ctypes.c_int(-1); d=ctypes.c_double()
        self.l.nearest(len(T),ptr(T),ptr(arr(p)),ctypes.byref(i),ctypes.byref(d))
        return int(i.value),float(d.value)

def ack(rack,x,L):
    t=math.tan(rack)
    return math.atan(t/(1-x*t/L))

def combine(parts):
    T=np.concatenate([p['T'] for p in parts])
    labels=[]
    for p in parts:
        labels.extend([p['name']]*len(p['T']))
    mats=[]
    for p in parts:
        mats.extend([p['material']]*len(p['T']))
    return arr(T),np.array(labels),np.array(mats)

def mm(v):
    return None if v is None else round(float(v)*1000,2)

def limits(iv):
    """Continuous first-contact limits starting at modelled ride pose."""
    valid=iv[:,0]<=iv[:,1]
    low,high=iv[:,0],iv[:,1]
    now=np.flatnonzero(valid & (low<=0) & (high>=0))
    if len(now):
        return dict(static=True,up=0.,down=0.,up_i=int(now[0]),down_i=int(now[0]),rest=now)
    above=np.flatnonzero(valid & (low>0))
    below=np.flatnonzero(valid & (high<0))
    ui=int(above[np.argmin(low[above])]) if len(above) else -1
    di=int(below[np.argmax(high[below])]) if len(below) else -1
    up=float(low[ui]) if ui>=0 else None
    down=float(high[di]) if di>=0 else None
    if up is not None and up>HI: up=None;ui=-1
    if down is not None and down<LO: down=None;di=-1
    return dict(static=False,up=HI if up is None else up,down=LO if down is None else down,
                up_i=ui,down_i=di,rest=now)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--source',type=Path,default=BASE/'source')
    ap.add_argument('--out',type=Path,default=BASE/'data')
    ap.add_argument('--fresh',action='store_true')
    a=ap.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='i8-measure-') as tmp:
        k=Kernel(tmp)
        run(a,k)

def run(a,k):
    ed=load(a.source/LODS['editable'])
    ET,EN,EM=combine([p for p in ed['parts'] if p['susp'] is None])
    signature={f:sha(a.source/f) for f in LODS.values()}
    for tool in ('measure.py','cyl.c','glb_io.py'):
        signature['tools/'+tool]=sha(BASE/'tools'/tool)
    all_data={}
    for lod,f in LODS.items():
        checkpoint=a.out/'checkpoints'/f'{lod}.json'
        if checkpoint.exists() and not a.fresh:
            d=json.loads(checkpoint.read_text())
            if d.get('signature')==signature:
                all_data[lod]=d
                print('resume',lod,flush=True)
                continue
        model=load(a.source/f)
        parts=model['parts']
        body=[p for p in parts if p['susp'] is None]
        T,N,M=combine(body)
        hubs={w:arr(model['nodes']['SUSP_'+w]['position']) for w in ('FL','FR','RL','RR')}
        L=float(hubs['RL'][1]-hubs['FL'][1])
        cache={}
        V=np.concatenate([p['vertices'] for p in parts])
        d=dict(signature=signature,file=f,sha256=sha(a.source/f),
               triangles=int(sum(len(p['T']) for p in parts)),
               bounds_min=V.min(0).round(6).tolist(),bounds_max=V.max(0).round(6).tolist(),
               materials=model['doc'].get('materials',[]),
               images=len(model['doc'].get('images',[])),
               hierarchy={w:model['nodes']['WHEEL_'+w]['chain'] for w in hubs},
               wheels={},dynamic=[],static=[])
        # Avoid recomputing bounding boxes for every label lookup.
        mins_all=ET.min(1); maxs_all=ET.max(1)
        def identify_fast(i,p):
            if lod=='editable': return str(N[i]),0.
            p=np.asarray(p,dtype=float); key=(int(i),tuple(np.round(p,5)))
            if key not in cache:
                dist=np.linalg.norm(np.maximum(0,np.maximum(mins_all-p,p-maxs_all)),axis=1)
                for radius in (.03,.10,10.):
                    ids=np.flatnonzero((EM==M[i]) & (dist<radius))
                    if len(ids): break
                if not len(ids): ids=np.arange(len(ET))
                j,dd=k.nearest(arr(ET[ids]),p)
                cache[key]=(str(EN[ids[j]]),mm(dd))
            return cache[key]

        def contact(i,p):
            if i<0:return dict(part='',batch='',material='',label_distance_mm=None,x_m=None,y_m=None,z_m=None,contact_angle_deg=None)
            name,dist=identify_fast(i,p)
            return dict(part=name,batch=str(N[i]),material=str(M[i]),label_distance_mm=dist,
                        x_m=round(float(p[0]),4),y_m=round(float(p[1]),4),z_m=round(float(p[2]),4))

        for w,h in hubs.items():
            tyre=[p for p in parts if p['wheel']==w and p['material'].startswith('Tyre')]
            if len(tyre)!=1: raise ValueError(f'{lod} {w}: expected one tyre, got {len(tyre)}')
            tv=tyre[0]['vertices']
            R0,W0=NOMINAL[w[0]]
            actual_R=float(np.hypot(tv[:,1]-h[1],tv[:,2]-h[2]).max())
            alo=float(tv[:,0].min()-h[0]); ahi=float(tv[:,0].max()-h[0])
            R=max(R0,actual_R); lo=min(-W0/2,alo); hi=max(W0/2,ahi)
            d['wheels'][w]=dict(hub=h.round(6).tolist(),actual_radius_mm=mm(actual_R),
                actual_width_mm=mm(ahi-alo),actual_axial_min_mm=mm(alo),actual_axial_max_mm=mm(ahi),
                envelope_radius_mm=mm(R),envelope_axial_min_mm=mm(lo),envelope_axial_max_mm=mm(hi),
                tyre_ground_min_mm=mm(float(tv[:,2].min())))

            # Broad phase uses triangle bounds, never only centroids.
            bmin=T.min(1); bmax=T.max(1)
            # A steered wheel extends at most radius + half-width in every horizontal direction.
            hr=math.hypot(R+.02,max(abs(lo),abs(hi))+.02)
            mask=(bmax[:,0]>=h[0]-hr)&(bmin[:,0]<=h[0]+hr)&(bmax[:,1]>=h[1]-hr)&(bmin[:,1]<=h[1]+hr)&\
                 (bmax[:,2]>=h[2]+LO-R-.02)&(bmin[:,2]<=h[2]+HI+R+.02)
            ids=np.flatnonzero(mask); TT=arr(T[ids])

            # Static radial profiles: actual outer lip and full tyre width.
            sign=1 if h[0]>0 else -1
            angles=list(range(0,181,10))
            for band in ('outer','full'):
                use_ids=ids; use_T=TT
                if band=='outer':
                    # Orthographic side silhouette of the painted body on this side.
                    use_ids=np.flatnonzero((M=='Ionic silver white') & (sign*T[:,:,0].mean(1)>0))
                    use_T=arr(T[use_ids])
                    planes=np.zeros(len(angles))
                    ds,ri=k.projected(use_T,h,sign,np.radians(angles))
                else:
                    planes=h[0]+np.linspace(lo,hi,21)
                    ds,ri,pi=k.rays(TT,h,planes,np.radians(angles))
                for ai,ang in enumerate(angles):
                    row=dict(lod=lod,wheel=w,band=band,angle_deg=ang,radius_mm=None,gap_mm=None,
                             height_mm=None,part='',x_m=None,y_m=None,z_m=None)
                    if ri[ai]>=0:
                        r=float(ds[ai]); th=math.radians(ang)
                        ti=int(use_ids[ri[ai]])
                        p=np.array([0.,h[1]+r*math.cos(th),h[2]+r*math.sin(th)])
                        if band=='outer':
                            # Lift the projected hit onto the intersected triangle edge.
                            tr=T[ti];best=None
                            for j in range(3):
                                u,v=tr[j],tr[(j+1)%3]
                                e=v[1:]-u[1:];den=float(e@e)
                                t=0. if den==0 else float(np.clip((p[1:]-u[1:])@e/den,0,1))
                                q=u+t*(v-u);dd=float(np.linalg.norm(q[1:]-p[1:]))
                                if best is None or dd<best[0]:best=(dd,q)
                            p=best[1]
                        else:
                            p[0]=planes[pi[ai]]
                        name,_=identify_fast(ti,p)
                        row.update(radius_mm=mm(r),gap_mm=mm(r-R),height_mm=mm(p[2]),part=name,
                                   x_m=round(float(p[0]),4),y_m=round(float(p[1]),4),z_m=round(float(p[2]),4))
                    d['static'].append(row)

            for rack in (RACKS if w[0]=='F' else [0.]):
                yaw=ack(rack,float(h[0]),L) if w[0]=='F' else 0.
                iv,ct=k.intervals(TT,h,yaw,lo,hi,R)
                lim=limits(iv)
                ivm,ctm=k.intervals(TT,h,yaw,lo-MARGIN,hi+MARGIN,R+MARGIN)
                lm=limits(ivm)
                radial,_=k.radial(TT,h,yaw,lo,hi,R)
                if lim['static']:
                    rest=lim['rest']
                    # Pick the most deeply intersecting triangle for the reported rest contact.
                    best=None
                    for j in rest:
                        depth=min(-iv[j,0],iv[j,1])
                        if best is None or depth>best[0]:best=(depth,int(j))
                    j=best[1]
                    p=T[ids[j]].mean(0)
                    # Use a point actually on the triangle boundary; distance is still to the original triangle.
                    up=contact(int(ids[j]),p)
                    down=dict(up)
                else:
                    up=contact(int(ids[lim['up_i']]),ct[lim['up_i'],0]) if lim['up_i']>=0 else contact(-1,None)
                    down=contact(int(ids[lim['down_i']]),ct[lim['down_i'],1]) if lim['down_i']>=0 else contact(-1,None)
                if up.get('y_m') is not None:
                    zz=up['z_m']-(h[2]+lim['up'])
                    up['contact_angle_deg']=round(math.degrees(math.atan2(zz,up['y_m']-h[1])),1)
                collisions={}
                for b in (-.22,-.12,-.072,0,.02,.04,.06,.072,.105,.12,.16,.1865,.22):
                    collisions[str(b)]=bool(np.any((iv[:,0]<=b)&(iv[:,1]>=b)))
                states={}
                for b in collisions:
                    bb=float(b)
                    hh=h.copy();hh[2]+=bb
                    rv,_=k.radial(TT,hh,yaw,lo,hi,R)
                    states[b]=dict(intersection=collisions[b],radial_clearance_mm=mm(rv))
                row=dict(lod=lod,wheel=w,rack_rad=rack,steer_deg=round(math.degrees(yaw),3),
                         rest_intersection=bool(lim['static']),
                         rest_radial_clearance_mm=mm(radial),
                         compression_contact_mm=mm(lim['up']),
                         compression_contact_found=bool(lim['static'] or lim['up_i']>=0),
                         droop_contact_mm=mm(lim['down']),
                         droop_contact_found=bool(lim['static'] or lim['down_i']>=0),
                         margin_7mm_compression_mm=mm(lm['up']),
                         margin_7mm_droop_mm=mm(lm['down']),
                         margin_rest_violation=bool(lm['static']),
                         up_contact=up,down_contact=down,states=states)
                d['dynamic'].append(row)
            (a.out/'progress.txt').write_text(f'{time.strftime("%Y-%m-%d %H:%M:%S %z")} {lod} {w} done\n')
            print(lod,w,'min compression',min(r['compression_contact_mm'] for r in d['dynamic'] if r['wheel']==w),
                  'min margin',min(r['margin_7mm_compression_mm'] for r in d['dynamic'] if r['wheel']==w),flush=True)
        write_json(checkpoint,d)
        all_data[lod]=d

    dynamic=[];static=[]
    for lod,d in all_data.items():
        static.extend(d['static'])
        for r in d['dynamic']:
            flat={k2:v for k2,v in r.items() if k2 not in ('up_contact','down_contact','states')}
            for prefix,c in (('up',r['up_contact']),('down',r['down_contact'])):
                for key,val in c.items():flat[prefix+'_'+key]=val
            dynamic.append(flat)
    write_csv(a.out/'dynamic_envelope.csv',dynamic)
    write_csv(a.out/'static_profile.csv',static)
    sampled=[]
    for lod,d in all_data.items():
        for r in d['dynamic']:
            for b,s in r['states'].items():
                sampled.append(dict(lod=lod,wheel=r['wheel'],rack_rad=r['rack_rad'],steer_deg=r['steer_deg'],
                                    compression_mm=round(float(b)*1000,2),**s))
    write_csv(a.out/'sampled_states.csv',sampled)
    summary={}
    for lod in ('near','mid','far','editable'):
        summary[lod]={}
        for axle in ('F','R'):
            rows=[r for r in all_data[lod]['dynamic'] if r['wheel'][0]==axle]
            worst=min(rows,key=lambda r:r['compression_contact_mm'])
            summary[lod][axle]=dict(min_compression_mm=worst['compression_contact_mm'],
                worst_wheel=worst['wheel'],worst_rack_rad=worst['rack_rad'],worst_steer_deg=worst['steer_deg'],
                part=worst['up_contact']['part'],
                min_margin_7mm_compression_mm=min(r['margin_7mm_compression_mm'] for r in rows),
                max_droop_contact_mm=max(r['droop_contact_mm'] for r in rows),
                rest_intersections=sum(r['rest_intersection'] for r in rows))
    write_json(a.out/'summary.json',summary)
    (a.out/'progress.txt').write_text(f'{time.strftime("%Y-%m-%d %H:%M:%S %z")} measurement done\n')
    print(json.dumps(summary,indent=1),flush=True)

if __name__=='__main__':
    main()
