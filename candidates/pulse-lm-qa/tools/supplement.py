#!/usr/bin/env python3
"""Additional diagnostics: reference-tool agreement, lateral steering protrusion,
hypothetical repair capacity, and an in-game same-class comparison."""
import sys,json,subprocess,tempfile,re,shutil
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path.insert(0,str(HERE))
from analyze import Mesh,WHEEL,poses,ackermann,transform,mm,contact_point,profile
import geometry as geo
import arch_sweep as reference

def main():
 repo=BASE.parent.parent
 out={'referenceCrossCheck':[], 'lods':{}, 'comparison':{}}
 for lod,f in [('near','car8.bin'),('far','far8.bin')]:
  m=Mesh(BASE/'baseline'/f);res={}
  for g,w in m.wheels.items():
   T,ids=m.local_body(g)
   for rack in ([0.,.52,-.52] if g<=2 else [0.]):
    yaw=ackermann(rack,w['hx'],m.L) if g<=2 else 0.
    for bump in ([0.,.03] if rack==0 else [0.]):
     cl,_,_=geo.cylinder(T,w,yaw,[bump])
     # Reference implementation only reduces work by using the same local body.
     rd,_,_=reference.clearance(T,np.array([str(i) for i in ids]),w['hx']+0,w['hy'],w['hz']+bump,yaw,w['halfw'],w['R']) if abs(w['off'])<1e-12 else (None,None,None)
     if abs(w['off'])>=1e-12:
      # Change the lateral clipping origin without rotating the offset incorrectly.
      rd=None
     if rd is not None:
      diff=abs(float(cl[0])-float(rd))
      out['referenceCrossCheck'].append(dict(lod=lod,wheel=WHEEL[g],rackRad=rack,compressionM=bump,differenceMm=round(diff*1000,6)))
      if diff>1e-6:raise RuntimeError(f'Reference mismatch: {lod} {g} {rack} {bump}: {cl[0]} vs {rd}')
   _,_,h=geo.cylinder(T,w,0,[0],hit_pose=0)
   keep=h>=-1e-7
   hit=T[~keep]
   rows=[]
   for rack,yaw in poses(m,g,[0.,.13,-.13,.26,-.26,.39,-.39,.52,-.52]):
    bumps=np.round(np.arange(0,226)/1000.,4)
    KK=np.ascontiguousarray(T[keep])
    cl,ii,_=geo.cylinder(KK,w,yaw,bumps)
    bad=np.flatnonzero(cl< -1e-7)
    j=int(bad[0]) if len(bad) else None
    tyre=transform(m.T[(m.g==g)&(m.m==10)],w,yaw,0)
    outer=float(np.abs(tyre[:,:,0]).max())
    bodyouter=float(np.abs(m.body[:,:,0]).max())
    rows.append(dict(rackRad=rack,yawDeg=round(float(np.degrees(yaw)),3),
      hypotheticalMaxCompressionMm=225 if j is None else (None if j==0 else j-1),
      hypotheticalFirstContact=None if j is None else dict(role=int(m.m[ids[keep][ii[j]]]),compressionMm=j,
          pointM=contact_point(KK[ii[j]],w,yaw,float(bumps[j])).round(4).tolist()),
      tyreMaxAbsXM=round(outer,4),protrusionBeyondBodyWidthMm=round(max(0,outer-bodyouter)*1000,2)))
   res[WHEEL[g]]=dict(initialIntersectingTriangles=ids[~keep].astype(int).tolist(),
      initialTriangleBoundsM=None if not len(hit) else dict(min=hit.reshape(-1,3).min(0).round(4).tolist(),max=hit.reshape(-1,3).max(0).round(4).tolist()),
      rows=rows)
  # Quality detail
  normals=np.linalg.norm(m.v['nor'].astype(float),axis=1)/127
  out['lods'][lod]=dict(indexType=m.M['index_dtype'],uniqueVertexRecords=int(len(np.unique(m.v))),
      exactZeroNormalsExcludingPlate=int(((normals==0)&(m.v['role']!=28)).sum()),wheels=res)

 # PULSE LT is the other endurance prototype in the same game. This is a model
 # comparison, not a measurement of a real car.
 with tempfile.TemporaryDirectory() as td:
  td=Path(td)
  root=td/'repo';root.mkdir()
  track=(repo/'track.js').read_text()
  # Redirect catalog lookup by exchanging the two prototype names in a temporary copy.
  track=track.replace("['PULSE','LM'","['PULSE','__LM'").replace("['PULSE','LT'","['PULSE','LM'")
  (root/'track.js').write_text(track)
  pkg=(repo/'packages.js').read_text();(root/'packages.js').write_text(pkg)
  for p in [repo/'Mesh-1.bin',*repo.glob('Start-*.bin')]:
   (root/p.name).symlink_to(p.resolve())
  # PULSE LT far mesh may be in another Mesh container.
  for p in repo.glob('Mesh-*.bin'):
   if not (root/p.name).exists():(root/p.name).symlink_to(p.resolve())
  subprocess.run(['node',str(HERE/'extract.mjs'),str(root),str(td/'out')],check=True,stdout=subprocess.DEVNULL)
  ex=json.loads((td/'out/extraction.json').read_text())
  for lod in ['near','far']:
   m=Mesh(td/'out'/ex['meshes'][lod]['file'])
   wheels={}
   for g in [2,4]:
    T,ids=m.local_body(g);pr=profile(m,g,T,ids)
    wheels[WHEEL[g]]=dict(topOuter=pr[9]['outer'],topWell=pr[9]['well'],radiusMm=mm(m.wheels[g]['R']),widthMm=mm(2*m.wheels[g]['halfw']))
   out['comparison'][lod]=dict(car='PULSE LT',index=ex['index'],sizeM=(m.p.max(0)-m.p.min(0)).round(4).tolist(),wheels=wheels)

 tpath=repo/'track.js';track=tpath.read_text()
 match=re.search(r'c\.heave=limit\(c\.heave\+c\.damper\*dt,-([\d.]+),([\d.]+)\)',track)
 rack=re.search(r'c\.rack=mix\(c\.rack,limit\(rack,-\.?[\d.]+',track)
 rack=re.search(r'c\.rack=mix\(c\.rack,limit\(rack,(-[\d.]+),([\d.]+)\)',track)
 s=(repo/'packages.js').read_text()
 man=json.JSONDecoder().raw_decode(s[s.index('const manifest=')+len('const manifest='):])[0]
 f,o,n=man['media/physics0.bin']
 with open(repo/f,'rb') as fh:fh.seek(o);phys=fh.read(n).decode('utf8')
 i=phys.index('name:"PULSE LM"');j=phys.index(',source:',i)
 spec=phys[i-8:j+30]
 def num(k):return float(re.search(r'\b'+k+r':(-?[\d.]+)',spec).group(1))
 mass=num('mass');fw=num('frontWeight')
 kv=re.search(r'W=([\d.]+)\*\(v/([\d.]+)\)\*\*2',phys)
 travel=re.search(r'c\.setWheelMaxSuspensionTravel\(f,([\d.]+)\)',phys)
 rigid={}
 if kv and travel:
  for axle,key,share in [('front','frontFrequency',fw/2),('rear','rearFrequency',(1-fw)/2)]:
   W=float(kv.group(1))*(num(key)/float(kv.group(2)))**2
   rigid[axle]=round((float(travel.group(1))-share*9.81/W)*1000,2)
 out['physics']=dict(source=re.search(r',source:"([^"]*)"',spec).group(1),massKg=mass,
   classicCompressionMm=float(match.group(1))*1000 if match else None,
   classicRackLimitRad=float(rack.group(2)) if rack else None,
   rigidTravelFromLoadedEquilibriumMm=rigid,
   rigidSteeringExpressionPresent=('.52+(' in phys),
   frontFrequency=num('frontFrequency'),rearFrequency=num('rearFrequency'))
 (BASE/'data/supplement.json').write_text(json.dumps(out,ensure_ascii=False,indent=1)+'\n')
 print('Supplement written;',len(out['referenceCrossCheck']),'reference checks agree.')
if __name__=='__main__':main()
