#!/usr/bin/env python3
"""補充診斷：把中央底板分開統計；不改變原始驗收判定。"""
import sys, json, csv, math
sys.dont_write_bytecode=True
import qa
import numpy as np

def writecsv(name,rows):
 with open(qa.DATA/name,'w',newline='',encoding='utf-8') as f:
  wr=csv.DictWriter(f,fieldnames=list(rows[0]));wr.writeheader();wr.writerows(rows)

rows=[];summary={};fmt=[]
for lod in ['near','far']:
 M=qa.load(lod);T=M['p'][M['I']];G=M['G'];R=M['R']
 ids=np.flatnonzero(G==0)
 body=T[ids];br=R[ids]
 # 兩個 LOD 開頭 12 面皆為相同的中央底板盒。
 floor=body[:12]
 assert np.allclose(floor.reshape(-1,3).min(0),[-.682,-1.758,.1],atol=.007)
 assert np.allclose(floor.reshape(-1,3).max(0),[.682,1.758,.158],atol=.001)
 keep=np.arange(len(body))>=12
 B=qa.arr(body[keep]);BR=br[keep];BI=ids[keep];BB=qa.bounds(B)
 L=float(sum(M['ax'][:2]))
 f=json.loads((qa.DATA/'acceptance.json').read_text())['format'][lod]
 fmt.append(dict(lod=lod,frontAxleMm=qa.mm(-M['ax'][0]),rearAxleMm=qa.mm(M['ax'][1]),radiusMm=qa.mm(M['ax'][2]),
  groups=json.dumps(f['groups']),vertices=f['vertices'],uniqueVertexRecords=f['uniqueVertexRecords'],
  uniquePositions=f['uniquePositions'],triangles=len(T),indexBits=f['indexBits'],
  plateVertices=f['plateUsedVertices'],plateTriangles=f['plateTriangles'],zeroNormals=f['zeroNormals'],
  degenerateTriangles=f['degenerateTriangles'],badIndices=f['badIndices'],
  role12Vertices=f['role12Vertices'],role12Triangles=sum(f['role12Triangles'].values()),
  bboxDeltaMm=f['bboxDeltaMm'],passed=f['pass']))
 for g,w in M['wheels'].items():
  hub=np.array([w['pivot'],w['hy'],w['hz']])
  local=[]
  for rack in (np.linspace(-.52,.52,9) if g<=2 else [0.]):
   yaw=qa.ack(float(rack),w['pivot'],L) if g<=2 else 0.
   # 固定輪、等間距升降；所有方向均含邊界。
   for b in sorted(set([-.220,-.180,-.108,-.072,-.036,0.]+[i*.020 for i in range(1,12)])):
    P=qa.transform(T[G==g],hub,yaw,float(b))
    wr=R[G==g]
    cy=qa.cylinder(B,w,yaw,float(b))
    k=int(np.argmin(cy[:,2]))
    nt,ht=qa.intersect(P[wr==10],B,BB,True)
    nw=qa.intersect(P[wr!=10],B,BB)
    nf=qa.intersect(P[wr==10],floor,qa.bounds(floor))
    up,ku=qa.first(cy,0)
    r=dict(lod=lod,group=g,wheel=w['label'],rackRad=round(float(rack),3),yawDeg=round(math.degrees(yaw),3),
      bumpMm=qa.mm(b),tyreFloorPairs=nf,tyreOtherBodyPairs=nt,tyreOtherBodyRoles=json.dumps(qa.hist_roles(ht,BR)),
      otherWheelOtherBodyPairs=nw,cylinderClearanceExcludingFloorMm=qa.mm(cy[k,2]),
      closestRole=int(BR[k]),closestBodyTriangle=int(BI[k]),closestCenterMm=json.dumps([qa.mm(x) for x in B[k].mean(0)]),
      tyreIntersectionCenterMm=json.dumps([qa.mm(x) for x in B[ht>0].mean((0,1))]) if nt else '')
    rows.append(r);local.append(r)
  st=next(r for r in local if r['rackRad']==0 and r['bumpMm']==0)
  low=min(local,key=lambda r:r['cylinderClearanceExcludingFloorMm'])
  co=qa.cylinder(B,w)
  # 排除近景輪內固定的 role 7 小件，只作定位分析。
  no7=BR!=7
  cy7=qa.cylinder(B[no7],w)
  hits=[r for r in local if r['tyreOtherBodyPairs']>0]
  straight=[r for r in hits if r['rackRad']==0 and r['bumpMm']>0]
  summary[f'{lod}_{g}']=dict(static=st,poses=len(local),hitPoses=len(hits),
    maxPairs=max(r['tyreOtherBodyPairs'] for r in local),minimum=low,
    firstStraightPositiveHitMm=min((r['bumpMm'] for r in straight),default=None),
    firstAnyPositiveStraightHit=min((r['bumpMm'] for r in local if r['rackRad']==0 and r['bumpMm']>0 and r['cylinderClearanceExcludingFloorMm']<=0),default=None))
writecsv('tyre_diagnostic.csv',rows)
writecsv('format.csv',fmt)
qa.save('diagnostic.json',summary)
print('diagnostic complete')
