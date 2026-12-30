#!/usr/bin/env python3
import csv,json,sys,collections
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent.parent
D=ROOT/'data'
def rows(n):
 with open(D/n,encoding='utf8') as f:return list(csv.DictReader(f))
def num(r,k):return int(r[k])
A=json.loads((D/'audit.json').read_text())
T=rows('tyre_sweep.csv');M=rows('mechanical_sweep.csv')

def tyre_sum(rs):
 if not rs:return {}
 hits=[r for r in rs if num(r,'tyreBodyPairs')>0]
 low=min(rs,key=lambda r:float(r['surfaceClearanceMm']))
 roles=collections.Counter();envroles=collections.Counter()
 for r in rs:
  roles.update(json.loads(r['tyreBodyRoles']))
  envroles.update(json.loads(r['envelopeRoles']))
 return dict(poses=len(rs),hitPoses=len(hits),pairs=sum(num(r,'tyreBodyPairs') for r in rs),
  maxPairs=max(num(r,'tyreBodyPairs') for r in rs),
  envelopePoses=sum(num(r,'envelopeOverlapTriangles')>0 for r in rs),
  envelopeOnlyPoses=sum(num(r,'envelopeOverlapTriangles')>0 and num(r,'tyreBodyPairs')==0 for r in rs),
  minClearanceMm=float(low['surfaceClearanceMm']),
  minAt={k:low[k] for k in ['yawDeg','bumpMm','spinDeg','closestBodyRole','closestBodyCenterMm']},
  roles=dict(roles),envelopeRoles=dict(envroles),
  example=None if not hits else {k:hits[0][k] for k in ['yawDeg','bumpMm','spinDeg','tyreBodyPairs','tyreBodyRoles','intersectionBodyCenterMm']})

def mech_sum(rs):
 if not rs:return {}
 out=dict(poses=len(rs))
 for name,ck,dk in [
  ('rotatingBody','rotatingNonTyreBodyPairs','rotatingBodyClearanceMm'),
  ('caliperBody','caliperBodyPairs','caliperBodyClearanceMm'),
  ('caliperWheel','caliperWheelPairs','caliperWheelClearanceMm')]:
  hits=[r for r in rs if num(r,ck)>0]
  low=min(rs,key=lambda r:float(r[dk]))
  poskey={'rotatingBody':'rotatingBodyPositionMm','caliperBody':'caliperBodyPositionMm','caliperWheel':'caliperWheelPositionMm'}[name]
  rolekey={'rotatingBody':'rotatingBodyRoles','caliperBody':'caliperBodyRoles','caliperWheel':'caliperWheelRoles'}[name]
  roles=collections.Counter()
  for r in rs:roles.update(json.loads(r[rolekey]))
  out[name]=dict(hitPoses=len(hits),pairs=sum(num(r,ck) for r in rs),maxPairs=max(num(r,ck) for r in rs),
    minClearanceMm=float(low[dk]),roles=dict(roles),
    example=None if not hits else dict(yawDeg=hits[0]['yawDeg'],bumpMm=hits[0]['bumpMm'],spinDeg=hits[0]['spinDeg'],positionMm=hits[0][poskey]),
    minAt=dict(yawDeg=low['yawDeg'],bumpMm=low['bumpMm'],
      positionMm=low[{'rotatingBody':'rotatingClosestBodyPositionMm','caliperBody':'caliperClosestBodyPositionMm','caliperWheel':'caliperWheelPositionMm'}[name]]))
 out['caliperTyrePairs']=sum(num(r,'caliperTyrePairs') for r in rs)
 return out

def subsets(rs):
 return dict(
  static=[r for r in rs if float(r['bumpMm'])==0 and float(r['innerCommandRad'])==0 and int(r['spinDeg'])==0],
  zeroHeight=[r for r in rs if float(r['bumpMm'])==0],
  rigid=[r for r in rs if r['withinRigidPhysics']=='1'],
  moderate=[r for r in rs if 0<=float(r['bumpMm'])<=35.001],
  all=[r for r in rs],
  plus220=[r for r in rs if float(r['bumpMm'])==220],
 )
S={}
csvout=[]
for lod in ['near','far']:
 for g in range(1,5):
  tr=[r for r in T if r['lod']==lod and int(r['group'])==g]
  mr=[r for r in M if r['lod']==lod and int(r['group'])==g]
  key=f'{lod}_{g}'
  S[key]=dict(wheel=tr[0]['wheel'],tyre={},mechanical={})
  for name,rs in subsets(tr).items():S[key]['tyre'][name]=tyre_sum(rs)
  for name,rs in subsets(mr).items():S[key]['mechanical'][name]=mech_sum(rs)
  for b in sorted(set(float(r['bumpMm']) for r in tr)):
   a=[r for r in tr if float(r['bumpMm'])==b];c=[r for r in mr if float(r['bumpMm'])==b]
   csvout.append(dict(lod=lod,group=g,wheel=tr[0]['wheel'],bumpMm=b,poses=len(a),
    tyreHitPoses=sum(num(r,'tyreBodyPairs')>0 for r in a),
    tyrePairs=sum(num(r,'tyreBodyPairs') for r in a),
    tyreMinClearanceMm=min(float(r['surfaceClearanceMm']) for r in a),
    envelopePoses=sum(num(r,'envelopeOverlapTriangles')>0 for r in a),
    rotatingBodyHitPoses=sum(num(r,'rotatingNonTyreBodyPairs')>0 for r in c),
    rotatingBodyPairs=sum(num(r,'rotatingNonTyreBodyPairs') for r in c),
    caliperBodyHitPoses=sum(num(r,'caliperBodyPairs')>0 for r in c),
    caliperBodyPairs=sum(num(r,'caliperBodyPairs') for r in c),
    caliperWheelHitPoses=sum(num(r,'caliperWheelPairs')>0 for r in c),
    caliperWheelPairs=sum(num(r,'caliperWheelPairs') for r in c),
    withinGenericSweep=int(-220<=b<=220),withinEstimatedRealTravel=int(-80<=b<=80)))
(D/'summary.json').write_text(json.dumps(S,ensure_ascii=False,indent=2)+'\n')
with open(D/'summary_by_travel.csv','w',newline='',encoding='utf8') as f:
 w=csv.DictWriter(f,fieldnames=list(csvout[0]));w.writeheader();w.writerows(csvout)
