#!/usr/bin/env python3
"""Sweep proposed travel, verify converted GLBs, hashes and analytical kernel."""
import argparse,json,math,tempfile,subprocess
from pathlib import Path
import numpy as np
from glb_io import load,sha,LODS
from measure import BASE,Kernel,RACKS,ack,combine,arr,write_json,write_csv,mm,NOMINAL
from convert import verify

ap=argparse.ArgumentParser()
ap.add_argument('--source',type=Path,default=BASE/'source')
ap.add_argument('--data',type=Path,default=BASE/'data')
ap.add_argument('--engine',type=Path,default=BASE/'engine')
ap.add_argument('--reference-data',type=Path,default=None)
a=ap.parse_args()
proposal=json.loads((a.data/'proposal.json').read_text())['axles']
manifest=json.loads((BASE/'source_manifest.json').read_text())
for f,h in manifest['files'].items():
    if f.startswith('source/'):
        p=a.source/Path(f).name
    else:p=BASE/f
    assert sha(p)==h,f'Input changed: {p}'

result={'conversions':{},'sweep':[],'assets':{}}
for lod in ('near','mid','far'):
    name=f'BMW-i8-{lod}-engine.glb'
    v=verify(a.source/LODS[lod],a.engine/name)
    delivered=BASE/'engine'/name
    assert sha(delivered)==v['sha256'],f'Rebuilt GLB differs: {name}'
    v['identical_to_delivered']=True
    result['conversions'][lod]=v

with tempfile.TemporaryDirectory(prefix='i8-verify-') as tmp:
 k=Kernel(tmp)
 # Independent elementary cases.
 tri=arr([[[ -1,-1,.4],[1,-1,.4],[0,2,.4]]])
 iv,_=k.intervals(tri,[0,0,0],0,-.1,.1,.35)
 assert abs(iv[0,0]-.05)<1e-8 and abs(iv[0,1]-.75)<1e-8,iv
 for lod in ('near','mid','far'):
  m=load(a.source/LODS[lod])
  d=json.loads((a.data/'checkpoints'/f'{lod}.json').read_text())
  T,N,M=combine([p for p in m['parts'] if p['susp'] is None])
  allT=np.concatenate([p['T'] for p in m['parts']])
  area=np.linalg.norm(np.cross(allT[:,1]-allT[:,0],allT[:,2]-allT[:,0]),axis=1)/2
  verts=np.unique(np.round(allT.reshape(-1,3),7),axis=0)
  result['assets'][lod]=dict(triangles=len(allT),unique_positions=len(verts),
      degenerate_triangles=int((area<5e-11).sum()),finite=bool(np.isfinite(allT).all()),
      bounds_min=m and d['bounds_min'],bounds_max=d['bounds_max'])

  for w,W in d['wheels'].items():
   h=arr(W['hub']);R=W['envelope_radius_mm']/1000
   lo=W['envelope_axial_min_mm']/1000;hi=W['envelope_axial_max_mm']/1000
   pr=proposal[w[0]]
   dl=int(pr['droop_mm']);up=int(pr['compression_hard_mm'])
   hr=math.hypot(R,max(abs(lo),abs(hi)))+.01
   mn=T.min(1);mx=T.max(1)
   mask=(mx[:,0]>=h[0]-hr)&(mn[:,0]<=h[0]+hr)&(mx[:,1]>=h[1]-hr)&(mn[:,1]<=h[1]+hr)&\
        (mx[:,2]>=h[2]-.225-R-.01)&(mn[:,2]<=h[2]+.225+R+.01)
   TT=arr(T[mask]);NN=N[mask]
   poses=0;collisions=0;continuous=0
   best=(1e30,None,None,-1)
   rows=[r for r in d['dynamic'] if r['wheel']==w]
   checks=0
   for row in rows:
    yaw=ack(row['rack_rad'],float(h[0]),float(d['wheels']['RL']['hub'][1]-d['wheels']['FL']['hub'][1])) if w[0]=='F' else 0.
    iv,_=k.intervals(TT,h,yaw,lo,hi,R)
    valid=iv[:,0]<=iv[:,1]
    continuous+=int(np.any(valid&(iv[:,0]<=up/1000)&(iv[:,1]>=dl/1000)))
    for b in range(dl,up+1):
     hh=h.copy();hh[2]+=b/1000
     dist,i=k.radial(TT,hh,yaw,lo,hi,R)
     hit=bool(np.any(valid&(iv[:,0]<=b/1000)&(iv[:,1]>=b/1000)))
     # Check independent radial test against analytic interval at sampled poses.
     if dist is not None and abs(dist)>1e-6:
        assert (dist<0)==hit,(lod,w,b,dist,hit)
     poses+=1;collisions+=int(hit)
     if dist is not None and dist<best[0]:best=(dist,b,row['steer_deg'],i)
    # Validate first-contact brackets for every steering case.
    c=row['compression_contact_mm']/1000
    for delta,expect in ((-.0005,False),(.0005,True)):
     hh=h.copy();hh[2]+=c+delta
     dist,_=k.radial(TT,hh,yaw,lo,hi,R)
     assert dist is not None and ((dist<0)==expect or abs(dist)<1e-6),(lod,w,'bracket',row,delta,dist)
     checks+=1
   loc=None
   if best[3]>=0:
    loc=dict(batch=str(NN[best[3]]),centroid_m=TT[best[3]].mean(0).round(4).tolist())
   rec=dict(lod=lod,wheel=w,poses=poses,collisions=collisions,continuous_colliding_steers=continuous,
            steering_cases=len(rows),contact_bracket_checks=checks,min_clearance_mm=mm(best[0]),
            min_compression_mm=best[1],min_steer_deg=best[2],min_location=loc)
   result['sweep'].append(rec)
   (a.data/'progress.txt').write_text(f'verify {lod} {w} done\n')
   print(json.dumps(rec),flush=True)

if a.reference_data:
 for f in ('dynamic_envelope.csv','static_profile.csv','bump_stop.csv','proposal.json','summary.json'):
  assert (a.data/f).read_bytes()==(a.reference_data/f).read_bytes(),f'Regenerated data differs: {f}'
 result['regenerated_data_identical']=True

mech=json.loads((a.data/'mechanical.json').read_text())
keys=['body_caliper','body_tyre','body_rim','body_disc','tyre_caliper','rim_caliper','disc_caliper']
result['mechanical']={}
for lod,v in mech.items():
 result['mechanical'][lod]={}
 for scope in ('proposed','all'):
  rows=[r for r in v['rows'] if scope=='all' or r['within_proposal']]
  result['mechanical'][lod][scope]=dict(poses=len(rows),
      **{key:sum(r[key]>0 for r in rows) for key in keys})
write_json(a.data/'verification.json',result)
flat=[]
for r in result['sweep']:
 q=dict(r);loc=q.pop('min_location') or {}
 q.update(min_batch=loc.get('batch'),min_centroid_m=json.dumps(loc.get('centroid_m')))
 flat.append(q)
write_csv(a.data/'proposed_sweep.csv',flat)
assert all(r['collisions']==0 and r['continuous_colliding_steers']==0 for r in result['sweep'])
print('MEASUREMENT BASELINE PASS: tyre envelope within proposed travel; this is not final game-model acceptance.')
