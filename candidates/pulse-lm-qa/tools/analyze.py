#!/usr/bin/env python3
"""PULSE LM QA preparation. Measurement only; does not modify game assets."""
import argparse, csv, json, math, sys, tempfile, time, hashlib, subprocess
from pathlib import Path
from collections import Counter
import numpy as np

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path.insert(0,str(HERE))
from meshcodec import parse,write

WHEEL={1:'FR',2:'FL',3:'RR',4:'RL'}
ROLE={
 3:'輪圈零件（依網格位置判定）',
 1:'車身烤漆',2:'玻璃',4:'深色飾件',5:'黑色材質／輪胎胎側',6:'亮面金屬',7:'金屬輪圈',
 8:'前燈',9:'尾燈',10:'輪胎',11:'煞車碟（依網格位置判定）',12:'橘紅色烤漆輪心飾件',
 13:'煞車卡鉗',16:'黑色內襯／輪內件',19:'深色尾部飾件',25:'深色標牌底件',
 26:'白色飾件',27:'標牌金屬飾件',28:'車牌'}

def mm(x):
    if x is None or abs(float(x))>1e6:return None
    return round(float(x)*1000,2)

def ackermann(rack,hx,L):
    t=math.tan(rack)
    return math.atan(t/(1.0-hx*t/L))

def check_rig(repo):
    """Fail if the shared runtime convention this measurement relies on has changed."""
    v=(repo/'coach.vert').read_text()
    required=[
      'vec3 hub=vec3(sign(p.x)*uDynamics.w,y,uAxle.z);',
      'float angle=atan(tangent/(1.-track*tangent/(uAxle.x+uAxle.y)));',
      'mat2 steer=mat2(c,s,-s,c);',
      'mat2 w=mat2(sc.y,sc.x,-sc.x,sc.y);',
      'p.z-=.48;p.yz=pitch*p.yz;p.xz=bank*p.xz;p.z+=.48+uDynamics.z;']
    missing=[s for s in required if s not in v]
    e=(repo/'engine.js').read_text()
    required_e="data.getUint8(j*12+10)===1&&data.getUint8(j*12+9)===10"
    if required_e not in e:missing.append(required_e)
    if missing:raise RuntimeError('Runtime wheel rig changed; review analysis: '+repr(missing))

class Mesh:
 def __init__(self,path):
    self.path=Path(path);self.M=parse(path);self.p=self.M['p'];self.v=self.M['v']
    self.I=self.M['idx'].astype(np.int64)
    self.T=np.ascontiguousarray(self.p[self.I])
    self.g=self.v['group'][self.I[:,0]].astype(int)
    self.m=self.v['role'][self.I[:,0]].astype(int)
    ref=self.p[np.asarray((self.v['group']==1)&(self.v['role']==10))]
    if not len(ref):raise ValueError('No group 1 tyre vertices')
    self.half=(ref[:,0].min()+ref[:,0].max())/2
    self.half=abs(float(self.half))
    self.L=float(self.M['ax'][0]+self.M['ax'][1])
    self.body_ids=np.flatnonzero(self.g==0)
    self.body=np.ascontiguousarray(self.T[self.body_ids])
    self.wheels={}
    for g in range(1,5):
        s=self.p[np.unique(self.I[(self.g==g)&(self.m==10)])]
        group_mean=self.p[np.unique(self.I[self.g==g])][:,0].mean()
        sign=1 if group_mean>0 else -1
        hx=sign*self.half
        hy=-float(self.M['ax'][0]) if g<=2 else float(self.M['ax'][1])
        hz=float(self.M['ax'][2])
        ref_ids=np.flatnonzero((self.g==g)&np.isin(self.m,[5,10]))
        refp=self.p[np.unique(self.I[ref_ids])]
        def cyl(P):
            lo=float(P[:,0].min());hi=float(P[:,0].max())
            return dict(xlo=lo,xhi=hi,off=(lo+hi)/2-hx,halfw=(hi-lo)/2,
                        R=float(np.hypot(P[:,1]-hy,P[:,2]-hz).max()))
        w=dict(hx=hx,hy=hy,hz=hz,sign=sign)
        primary=cyl(s)
        w.update(primary)
        w['extended']=dict(hx=hx,hy=hy,hz=hz,**cyl(refp))
        self.wheels[g]=w

 def local_body(self,g):
    w=self.wheels[g];T=self.body
    lo=T.min(1);hi=T.max(1)
    # Conservative bounds: no triangle is discarded solely because its centroid is far away.
    mask=(hi[:,0]>=w['hx']-.75)&(lo[:,0]<=w['hx']+.75)&(hi[:,1]>=w['hy']-.75)&(lo[:,1]<=w['hy']+.75)&(hi[:,2]>=w['hz']-1.0)&(lo[:,2]<=w['hz']+1.05)
    return np.ascontiguousarray(T[mask]),self.body_ids[mask]

 def label(self,i):
    return f"m{int(self.m[i])}"

def transform(T,w,yaw=0.,bump=0.,spin=0.):
    P=np.array(T,dtype=np.float64,copy=True)
    if spin:
        y=P[:,:,1]-w['hy'];z=P[:,:,2]-w['hz'];c=math.cos(spin);s=math.sin(spin)
        P[:,:,1]=w['hy']+c*y-s*z
        P[:,:,2]=w['hz']+s*y+c*z
    x=P[:,:,0]-w['hx'];y=P[:,:,1]-w['hy'];c=math.cos(yaw);s=math.sin(yaw)
    P[:,:,0]=w['hx']+c*x-s*y
    P[:,:,1]=w['hy']+s*x+c*y
    P[:,:,2]+=bump
    return np.ascontiguousarray(P)

def counts(a):
    return {f"m{int(k)}":int(v) for k,v in sorted(Counter(np.asarray(a).tolist()).items())}

def poses(mesh,g,racks):
    w=mesh.wheels[g]
    if g>2:return [(0.,0.)]
    return [(r,ackermann(r,w['hx'],mesh.L)) for r in racks]

def clipped(tri,w,yaw):
    c=math.cos(yaw);s=math.sin(yaw)
    dx=tri[:,0]-w['hx'];dy=tri[:,1]-w['hy']
    poly=[np.array([c*dx[k]+s*dy[k]-w['off'],-s*dx[k]+c*dy[k],tri[k,2]-w['hz']]) for k in range(3)]
    for plane,sign in [(-w['halfw'],1),(w['halfw'],-1)]:
        out=[]
        for k,a in enumerate(poly):
            b=poly[(k+1)%len(poly)]
            ia=sign*(a[0]-plane)>=-1e-12;ib=sign*(b[0]-plane)>=-1e-12
            if ia:out.append(a)
            if ia!=ib:
                t=(plane-a[0])/(b[0]-a[0]);out.append(a+t*(b-a))
        poly=out
    return poly

def contact_point(tri,w,yaw,bump):
    poly=clipped(tri,w,yaw)
    if not poly:
        p=tri.mean(0)
    else:
        origin=np.array([0.,bump])
        best=None
        for k,a in enumerate(poly):
            b=poly[(k+1)%len(poly)]
            e=b[1:]-a[1:];den=float(e@e)
            t=0. if den<1e-30 else float(np.clip((origin-a[1:])@e/den,0,1))
            q=a+t*(b-a)
            d=float(np.linalg.norm(q[1:]-origin))
            if best is None or d<best[0]:best=(d,q)
        q=best[1]
        x=q[0]+w['off'];y=q[1];c=math.cos(yaw);s=math.sin(yaw)
        p=np.array([w['hx']+c*x-s*y,w['hy']+s*x+c*y,w['hz']+q[2]])
    return p

def envelope_row(mesh,T,ids,w,yaw,bumps):
    import geometry as geo
    cl,ii,_=geo.cylinder(T,w,yaw,bumps)
    z=int(np.argmin(np.abs(bumps)))
    def contact(j):
        if j is None or ii[j]<0:return None
        k=int(ii[j]);i=int(ids[k]);p=contact_point(T[k],w,yaw,float(bumps[j]))
        dx=p[0]-w['hx'];dy=p[1]-w['hy'];c=math.cos(yaw);s=math.sin(yaw)
        ly=-s*dx+c*dy
        return dict(triangle=i,role=int(mesh.m[i]),compressionMm=round(float(bumps[j])*1000,1),
                    pointM=[round(float(x),4) for x in p],
                    angleDeg=round(math.degrees(math.atan2(p[2]-w['hz']-bumps[j],ly))%360,1))
    collision=cl < -1e-7
    if not collision[z]:
        j=z
        while j+1<len(bumps) and not collision[j+1]:j+=1
        maximum=round(float(bumps[j])*1000,1)
        first=contact(j+1) if j+1<len(bumps) else None
        state='clear'
    else:
        maximum=None;first=contact(z);state='intersection'
    droop=None
    if collision[z]:
        j=z
        while j>=0 and collision[j]:j-=1
        if j>=0:droop=round(float(bumps[j])*1000,1)

    # Aggregate the shared classic-physics compression range, 0..105 mm.
    ranges={}
    for label,limit in [('proposedRepairTarget',30),('sharedClassic',105),('extended',225)]:
        end=z+limit+1
        values=cl[z:end];j=z+int(np.argmin(values))
        union=np.zeros(len(T),bool);max_count=0
        for step in range(z,end,5):
            _,_,hits=geo.cylinder(T,w,yaw,[bumps[step]],hit_pose=0)
            h=hits < -1e-7
            union |= h;max_count=max(max_count,int(h.sum()))
        ranges[label]=dict(rangeMm=[0,limit],colliding1mmSamples=int(collision[z:end].sum()),
                           samples=int(end-z),uniqueBodyTrianglesAt5mm=int(union.sum()),
                           maxBodyTrianglesAt5mm=max_count,roles=counts(mesh.m[ids[union]]),
                           minRadialClearanceMm=mm(cl[j]),worstContact=contact(j))
    # Identify separate free intervals above rest for diagnosis only.
    free=np.flatnonzero(~collision[z:])+z
    return dict(state=state,restClearanceMm=mm(cl[z]),maxCompressionMm=maximum,
                reachesUpperLimit=bool(not collision[z] and not collision[-1] and maximum is not None and abs(maximum-bumps[-1]*1000)<.01),
                firstFreeDroopMm=droop,contact=first,
                collidingCompressionSamples=int(collision[z:].sum()),
                freeCompressionSamples=int(len(free)),ranges=ranges)

def profile(mesh,g,T,ids):
    import geometry as geo
    w=mesh.wheels[g];sign=w['sign']
    outer=w['xhi'] if sign>0 else w['xlo']
    inner=w['xlo'] if sign>0 else w['xhi']
    width=abs(outer-inner)
    # Outer visible band: outer 45% of the tyre, plus body up to 100 mm outboard.
    outer_planes=[outer+sign*d for d in np.linspace(-.45*width,.10,12)]
    well_planes=np.linspace(inner+.001,outer-.001,15)
    angles=[a for a in range(0,181,10)]
    od,oi,op=geo.section(T,w,outer_planes,angles)
    wd,wi,wp=geo.section(T,w,well_planes,angles)
    paint=mesh.m[ids]==1
    pd,pi,pp=geo.section(np.ascontiguousarray(T[paint]),w,outer_planes,angles)
    pids=ids[paint]
    def rec(d,i,p,source):
        if i<0 or d>w['R']+.45:return None
        return dict(radiusMm=mm(d),gapMm=mm(d-w['R']),role=int(mesh.m[source[i]]),triangle=int(source[i]),xM=round(float(p),4))
    return [dict(angleDeg=a,outer=rec(od[k],oi[k],op[k],ids),well=rec(wd[k],wi[k],wp[k],ids),paint=rec(pd[k],pi[k],pp[k],pids)) for k,a in enumerate(angles)]

def inventory(mesh):
    v=mesh.v;T=mesh.T;I=mesh.I
    cross=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0])
    area=np.linalg.norm(cross,axis=1)/2
    normals=np.linalg.norm(v['nor'].astype(float),axis=1)
    mixed_roles=np.any(v['role'][I]!=v['role'][I[:,0,None]],axis=1)
    mixed_groups=np.any(v['group'][I]!=v['group'][I[:,0,None]],axis=1)
    with tempfile.TemporaryDirectory() as d:
        q=Path(d)/'roundtrip.bin';write(q,mesh.M)
        exact=q.read_bytes()==mesh.path.read_bytes()
    roles={}
    for r in np.unique(v['role']):
        r=int(r)
        roles[str(r)]=dict(description=ROLE.get(r,'未命名'),vertices=int((v['role']==r).sum()),
                           triangles=int((mesh.m==r).sum()),
                           trianglesByGroup={str(int(g)):int(((mesh.m==r)&(mesh.g==g)).sum()) for g in np.unique(mesh.g[mesh.m==r])})
    return dict(file=mesh.path.name,bytes=mesh.path.stat().st_size,
                sha256=hashlib.sha256(mesh.path.read_bytes()).hexdigest(),
                vertices=len(v),triangles=len(T),axleHeaderM=[round(float(x),5) for x in mesh.M['ax']],
                wheelbaseM=round(mesh.L,5),engineHalfTrackM=round(mesh.half,5),
                bboxMinM=mesh.p.min(0).round(4).tolist(),bboxMaxM=mesh.p.max(0).round(4).tolist(),
                sizeM=(mesh.p.max(0)-mesh.p.min(0)).round(4).tolist(),
                trianglesByGroup={str(int(g)):int((mesh.g==g).sum()) for g in np.unique(mesh.g)},
                roles=roles,role12Used=bool(np.any(mesh.m==12)),
                degenerateTriangles=int((area<=5e-11).sum()),
                zeroOrShortNormals=int(((normals/127<.5)&(v['role']!=28)).sum()),
                mixedRoleTriangles=int(mixed_roles.sum()),mixedGroupTriangles=int(mixed_groups.sum()),
                unusedVertices=int(len(v)-len(np.unique(I))),roundTripByteExact=exact)

def mechanical(mesh,g,T,ids,racks,step_mm=10):
    import geometry as geo
    w=mesh.wheels[g]
    BB=geo.bounds(T)
    parts={
      'caliper':np.flatnonzero(mesh.g==g+4),
      'brakeDisc':np.flatnonzero((mesh.g==g)&(mesh.m==11)),
      'rimAndHub':np.flatnonzero((mesh.g==g)&~np.isin(mesh.m,[5,10,11])),
    }
    result={}
    for name,pidx in parts.items():
        P=np.ascontiguousarray(mesh.T[pidx])
        rows=[]
        # Brake discs, rims and hub rotate; calipers only steer.
        spins=[0.] if name=='caliper' else [0.,math.pi/2,math.pi,3*math.pi/2]
        if not len(P):
            result[name]=dict(triangles=0,rows=[]);continue
        # Prefilter body against the full swept extent of this part to reduce runtime.
        radius=float(np.hypot(P[:,:,0]-w['hx'],np.hypot(P[:,:,1]-w['hy'],P[:,:,2]-w['hz'])).max())
        sel=(BB[:,3]>=w['hx']-radius)&(BB[:,0]<=w['hx']+radius)&(BB[:,4]>=w['hy']-radius)&(BB[:,1]<=w['hy']+radius)&(BB[:,5]>=w['hz']-radius)&(BB[:,2]<=w['hz']+radius+.225)
        BT=np.ascontiguousarray(T[sel]);BI=ids[sel];bb=geo.bounds(BT)
        for rack,yaw in poses(mesh,g,racks):
            hits=[];first_roles={};all_roles=Counter();tested=0
            for bmm in range(0,221,step_mm):
                pair_count=0;hit_roles=Counter()
                for spin in spins:
                    Q=transform(P,w,yaw,bmm/1000,spin)
                    c,mask,_=geo.intersect(Q,BT,bb,masks=True);tested+=1
                    pair_count+=c
                    if c:hit_roles.update(mesh.m[BI[mask>0]].tolist())
                if name=='caliper':
                    # Detect body surfaces fully contained inside the closed caliper box,
                    # which a surface-only intersection test would miss.
                    contained=caliper_containment(mesh,P,w,BT,yaw,bmm/1000)
                    if contained.any():
                        pair_count+=int(contained.sum());hit_roles.update(mesh.m[BI[contained]].tolist())
                if pair_count:
                    hits.append(bmm);all_roles.update(hit_roles)
                    if len(hits)==1:first_roles={f"m{int(k)}":int(v) for k,v in sorted(hit_roles.items())}
            rows.append(dict(rackRad=round(rack,4),yawDeg=round(math.degrees(yaw),2),
                             restHit=0 in hits,firstHitMm=hits[0] if hits else None,
                             hitCompressionMm=hits,firstRoles=first_roles,
                             bodyRoles={f"m{int(k)}":int(v) for k,v in sorted(all_roles.items())},testedPoses=tested))
        result[name]=dict(triangles=int(len(P)),rows=rows,
                          firstHitMm=min((r['firstHitMm'] for r in rows if r['firstHitMm'] is not None),default=None),
                          restHit=any(r['rackRad']==0 and r['restHit'] for r in rows))
    # Internal wheel assembly checks at rest: caliper against each wheel component.
    cal=np.ascontiguousarray(mesh.T[mesh.g==g+4])
    internal={}
    for role in np.unique(mesh.m[mesh.g==g]):
        role=int(role);P=np.ascontiguousarray(mesh.T[(mesh.g==g)&(mesh.m==role)])
        BB2=geo.bounds(P)
        by=[]
        for spin in [0.,math.pi/2,math.pi,3*math.pi/2]:
            Q=cal if spin==0 else transform(cal,w,spin=-spin)
            by.append(geo.intersect(Q,P,BB2))
        internal[f"m{role}"]=dict(pairsAtSpin0=by[0],pairsByQuarterTurn=by)
    result['caliperVsWheel']=internal
    return result

def caliper_containment(mesh,P,w,BT,yaw,bump):
    if not len(BT) or not len(P):return np.zeros(len(BT),bool)
    lo=P.reshape(-1,3).min(0);hi=P.reshape(-1,3).max(0)
    # Test body centroids and vertices; every body triangle whose three vertices are
    # inside is contained because the box is convex.
    out=np.zeros(len(BT),bool)
    shift=np.array([w['hx'],w['hy'],w['hz']])
    # Restrict by world bounds first.
    c=BT.mean(1)
    center=transform(np.array([[(lo+hi)/2,(lo+hi)/2,(lo+hi)/2]]),w,yaw,bump)[0,0]
    rad=np.linalg.norm(hi-lo)/2
    extents=np.linalg.norm(BT-c[:,None,:],axis=2).max(1)
    cand=np.flatnonzero(np.linalg.norm(c-center,axis=1)<=rad+extents)
    if not len(cand):return out
    pts=np.concatenate([BT[cand],c[cand,None,:]],axis=1)
    x=pts[:,:,0]-w['hx'];y=pts[:,:,1]-w['hy']
    cs=math.cos(yaw);sn=math.sin(yaw)
    q=np.stack([w['hx']+cs*x+sn*y,w['hy']-sn*x+cs*y,pts[:,:,2]-bump],axis=2)
    inside=np.all((q>lo+1e-6)&(q<hi-1e-6),axis=2).any(1)
    out[cand]=inside
    return out

def analyze(path,lod,racks):
    import geometry as geo
    start=time.time();mesh=Mesh(path)
    result=dict(inventory=inventory(mesh),wheels={})
    bumps=np.round(np.arange(-80,226,1)/1000,4)
    z=int(np.argmin(np.abs(bumps)))
    for g in range(1,5):
        w=mesh.wheels[g];T,ids=mesh.local_body(g)
        cl,ii,hits=geo.cylinder(T,w,0.,[0.],hit_pose=0)
        hitmask=hits< -1e-7
        hi=ids[hitmask]
        static_by={}
        for role in sorted(set(mesh.m[hi].tolist())):
            sel=mesh.m[hi]==role
            static_by[f"m{int(role)}"]=dict(triangles=int(sel.sum()),minRadialClearanceMm=mm(hits[hitmask][sel].min()))
        # Actual tyre triangle surfaces at rest, as a cross-check of the solid cylinder.
        tyre=np.ascontiguousarray(mesh.T[(mesh.g==g)&np.isin(mesh.m,[5,10])])
        actual,bm,_=geo.intersect(tyre,T,masks=True)
        actual_all=0;actual_roles=Counter()
        whole=np.ascontiguousarray(mesh.T[(mesh.g==g)])
        actual_all,bm2,_=geo.intersect(whole,T,masks=True)

        rows=[]
        for rack,yaw in poses(mesh,g,racks):
            row=envelope_row(mesh,T,ids,w,yaw,bumps)
            ew=w['extended']
            if all(abs(ew[k]-w[k])<1e-12 for k in ['off','halfw','R']):
                ext=dict(state=row['state'],restClearanceMm=row['restClearanceMm'],maxCompressionMm=row['maxCompressionMm'])
            else:
                e=envelope_row(mesh,T,ids,ew,yaw,bumps)
                ext=dict(state=e['state'],restClearanceMm=e['restClearanceMm'],maxCompressionMm=e['maxCompressionMm'])
            row.update(rackRad=round(rack,4),yawDeg=round(math.degrees(yaw),3),
                       innerOuter=('inner' if abs(yaw)>abs(rack)+1e-9 else 'outer') if abs(rack)>1e-9 else 'straight',
                       extendedTyre=ext)
            rows.append(row)
        # Body parts outside the tyre cylinder are checked separately.
        mech=mechanical(mesh,g,T,ids,[r for r in racks if abs(r)<1e-9 or abs(abs(r)-.52)<1e-9 or abs(abs(r)-.26)<1e-9])
        prof=profile(mesh,g,T,ids)
        tyre_outer=max(w['sign']*w['xlo'],w['sign']*w['xhi'])
        result['wheels'][WHEEL[g]]=dict(
            group=g,caliperGroup=g+4,
            tyre=dict(pivotM=[round(w['hx'],5),round(w['hy'],5),round(w['hz'],5)],
                      radiusMm=mm(w['R']),widthMm=mm(2*w['halfw']),xMinM=round(w['xlo'],5),xMaxM=round(w['xhi'],5),
                      centerOffsetM=round(w['off'],5),
                      extendedRadiusMm=mm(w['extended']['R']),extendedWidthMm=mm(2*w['extended']['halfw'])),
            static=dict(intersectingBodyTriangles=int(hitmask.sum()),byRole=static_by,
                        minRadialClearanceMm=mm(cl[0]),
                        actualTyreSurfacePairs=int(actual),actualTyreBodyRoles=counts(mesh.m[ids[bm>0]]),
                        actualWholeWheelSurfacePairs=int(actual_all),actualWholeWheelBodyRoles=counts(mesh.m[ids[bm2>0]])),
            profile=prof,dynamic=rows,mechanical=mech)
        print(f"{lod} {WHEEL[g]}: rest {mm(cl[0])} mm, body hits {int(hitmask.sum())}, "
              f"sweep {[(r['rackRad'],r['maxCompressionMm']) for r in rows]}, {time.time()-start:.1f}s",flush=True)
    return result

def write_tables(data,out):
    with open(out/'dynamic_envelope.csv','w',newline='') as f:
        wr=csv.writer(f)
        wr.writerow(['lod','wheel','rack_rad','wheel_angle_deg','inner_outer','clearance_at_zero_compression_mm','max_compression_without_contact_mm','first_contact_role','contact_angle_deg','extended_tyre_state','extended_tyre_max_compression_mm','unique_body_triangles_0_105','colliding_samples_0_105','min_clearance_0_105_mm','worst_role_0_105','worst_point_0_105_m'])
        for lod,d in data['lods'].items():
            for name,w in d['wheels'].items():
                for r in w['dynamic']:
                    c=r['contact'] or {}
                    wr.writerow([lod,name,r['rackRad'],r['yawDeg'],r['innerOuter'],r['restClearanceMm'],
                                 '' if r['maxCompressionMm'] is None else r['maxCompressionMm'],
                                 c.get('role',''),c.get('angleDeg',''),r['extendedTyre']['state'],
                                 '' if r['extendedTyre']['maxCompressionMm'] is None else r['extendedTyre']['maxCompressionMm'],
                                 r['ranges']['sharedClassic']['uniqueBodyTrianglesAt5mm'],
                                 r['ranges']['sharedClassic']['colliding1mmSamples'],
                                 r['ranges']['sharedClassic']['minRadialClearanceMm'],
                                 (r['ranges']['sharedClassic']['worstContact'] or {}).get('role',''),
                                 (r['ranges']['sharedClassic']['worstContact'] or {}).get('pointM','')])
    with open(out/'static_profile.csv','w',newline='') as f:
        wr=csv.writer(f);wr.writerow(['lod','wheel','angle_deg','outer_gap_mm','outer_role','paint_gap_mm','well_gap_mm','well_role','outer_radius_mm','paint_radius_mm'])
        for lod,d in data['lods'].items():
            for name,w in d['wheels'].items():
                for r in w['profile']:
                    o=r['outer'] or {};p=r['paint'] or {};q=r['well'] or {}
                    wr.writerow([lod,name,r['angleDeg'],o.get('gapMm',''),o.get('role',''),p.get('gapMm',''),q.get('gapMm',''),q.get('role',''),o.get('radiusMm',''),p.get('radiusMm','')])

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--near',default=str(BASE/'baseline/car8.bin'))
    ap.add_argument('--far',default=str(BASE/'baseline/far8.bin'))
    ap.add_argument('--out',default=str(BASE/'data'))
    ap.add_argument('--repo',default=str(BASE.parent.parent))
    args=ap.parse_args()
    start=time.time()
    repo=Path(args.repo);check_rig(repo)
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    racks=[0.,.13,-.13,.26,-.26,.39,-.39,.52,-.52]
    data=dict(car='PULSE LM',carIndex=8,coordinates='+X driver left; -Y forward; +Z up',
              maxRackRad=.52,compressionStepMm=1,compressionRangeMm=[-80,225],lods={})
    for lod in ['near','far']:
        data['lods'][lod]=analyze(getattr(args,lod),lod,racks)
    data['elapsedSeconds']=round(time.time()-start,2)
    (out/'analysis.json').write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n')
    write_tables(data,out)
    print('Analysis completed in',data['elapsedSeconds'],'seconds',flush=True)

if __name__=='__main__':main()
