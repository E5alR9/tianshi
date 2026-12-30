#!/usr/bin/env python3
"""依更正規則重新分類現有資料；只補算真實行程估計內缺少的少量取樣。"""
import sys,json,csv,math,time
sys.dont_write_bytecode=True
import numpy as np
import qa,audit
from pathlib import Path

ROOT=qa.ROOT;DATA=qa.DATA
REAL=(-80.,80.)
EXTRA=[-80.,3.,10.,80.]

def read(name):
 with open(DATA/name,encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def write(name,rows):
 with open(DATA/name,'w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)

def classify(g):
 g=int(g)
 if 1<=g<=4:return '旋轉件誤用'
 if 5<=g<=8:return '合規固定卡鉗'
 return '車身非旋轉件：保留原設計並人工確認'

def main():
 start=time.time()
 A=json.loads((DATA/'audit.json').read_text())
 models={lod:qa.load(lod) for lod in ['near','far']}
 role_rows=[]
 nearHalf=models['near']['engineHalfTrack']
 et=[];em=[]
 reuse='--reuse' in sys.argv
 for lod,M in models.items():
  T=M['p'][M['I']];G=M['G'];R=M['R'];I=M['I']
  f=A['format'][lod]
  for g in range(9):
   tri=np.any(M['m'][I]==12,axis=1)
   role_rows.append(dict(lod=lod,group=g,
    groupType='車身' if g==0 else ('旋轉輪組' if g<=4 else '固定卡鉗'),
    role12Vertices=int(((M['m']==12)&(M['g']==g)).sum()),
    role12Triangles=int((tri&(G==g)).sum()),classification=classify(g) if np.any((M['m']==12)&(M['g']==g)) else '無 role 12'))
  misuse=int(np.isin(M['g'],[1,2,3,4])[M['m']==12].sum())
  f['role12RotatingVertices']=misuse
  f['role12RotatingTriangles']=sum(r['role12Triangles'] for r in role_rows if r['lod']==lod and 1<=r['group']<=4)
  f['role12Compliant']=misuse==0
  f['pass']=bool(f['headerOk'] and f['groups']==list(range(9)) and f['plateTriangles']==4 and
    f['plateUsedVertices']==8 and (lod!='far' or (f['vertices']<=65535 and f['indexBits']==16)) and
    f['zeroNormalsNonPlate']==0 and f['degenerateTriangles']==0 and f['badIndices']==0 and
    misuse==0 and f['mixedGroupTriangles']==0)
  if reuse:continue
  body_ids=np.flatnonzero(G==0);body=T[body_ids];Br0=R[body_ids];BB=qa.bounds(body)
  wheelbase=float(sum(M['ax'][:2]))
  for g in range(1,5):
   w=dict(A['wheels'][lod][str(g)])
   w['pivot']=w['sign']*nearHalf
   hub=np.array([w['pivot'],w['hy'],w['hz']])
   wheel=T[G==g];wr=R[G==g];cal=T[G==g+4]
   reach=max(float(np.hypot(x[:,0]-hub[0],x[:,1]-hub[1]).max()) for x in [wheel.reshape(-1,3),cal.reshape(-1,3)])
   margin=reach+.55
   sel=(BB[:,3]>=hub[0]-margin)&(BB[:,0]<=hub[0]+margin)&(BB[:,4]>=hub[1]-margin)&(BB[:,1]<=hub[1]+margin)&(BB[:,5]>=w['hz']-.3-margin)&(BB[:,2]<=w['hz']+.3+margin)
   B=qa.arr(body[sel]);Br=Br0[sel];Bid=body_ids[sel]
   bt=audit.Tree(B);ct=audit.Tree(cal)
   checks={}
   for spin in [0,60]:
    P=qa.transform(wheel,hub,spin=math.radians(spin))
    n,h,d,k,ft=ct.query(P,True)
    checks[spin]=dict(caliperWheelPairs=n,caliperTyrePairs=ct.query(P[wr==10],False)[0],
      caliperWheelRoles=audit.js(qa.hist_roles(h,R[G==g+4])),caliperWheelClearanceMm=qa.mm(d),
      caliperWheelPositionMm=audit.center(cal[ft]) if ft>=0 else (audit.center(cal[k]) if k>=0 else ''))
   for ff in (np.linspace(-1,1,9) if g<=2 else [0.]):
    ff=float(ff)
    rack,yaw=audit.steering(ff,w,wheelbase) if g<=2 else (0.,0.)
    calresults={}
    for bmm in EXTRA:
     b=bmm/1000
     env=audit.cylinder_at(B,w,yaw,b)[:,2];overlap=np.flatnonzero(env<=1e-9)
     nc,hc,dc,kc,fc=bt.query(qa.transform(cal,hub,yaw,b),True)
     lim=A['specs']['travel']['front' if g<=2 else 'rear']
     for spin in [0,60]:
      P=qa.transform(wheel,hub,yaw,b,spin=math.radians(spin))
      nt,ht,dt,kt,ft=bt.query(P[wr==10],True)
      nm,hm,dm,km,fm=bt.query(P[wr!=10],True)
      base=dict(lod=lod,group=g,wheel=w['label'],innerCommandRad=round(ff*.52,5),
        rackRad=round(rack,5),yawDeg=round(math.degrees(yaw),3),bumpMm=float(bmm),spinDeg=spin,
        withinRigidPhysics=int(lim['droopM']-1e-7<=b<=lim['compressionM']+1e-7))
      et.append(dict(**base,tyreBodyPairs=nt,tyreBodyRoles=audit.js(qa.hist_roles(ht,Br)),
        intersectionBodyTriangle=int(Bid[ft]) if ft>=0 else '',
        intersectionBodyCenterMm=audit.center(B[ft]) if ft>=0 else '',
        surfaceClearanceMm=qa.mm(dt),closestBodyTriangle=int(Bid[kt]) if kt>=0 else '',
        closestBodyRole=int(Br[kt]) if kt>=0 else '',
        closestBodyCenterMm=audit.center(B[kt]) if kt>=0 else '',
        envelopeOverlapTriangles=len(overlap),
        envelopeMaxRadialOverlapMm=qa.mm(-float(env[overlap].min())) if len(overlap) else 0,
        envelopeRoles=audit.js({str(int(r)):int((Br[overlap]==r).sum()) for r in np.unique(Br[overlap])})))
      em.append(dict(**base,rotatingNonTyreBodyPairs=nm,rotatingBodyRoles=audit.js(qa.hist_roles(hm,Br)),
        rotatingBodyPositionMm=audit.center(B[fm]) if fm>=0 else '',rotatingBodyClearanceMm=qa.mm(dm),
        rotatingClosestBodyPositionMm=audit.center(B[km]) if km>=0 else '',
        caliperBodyPairs=nc,caliperBodyRoles=audit.js(qa.hist_roles(hc,Br)),
        caliperBodyPositionMm=audit.center(B[fc]) if fc>=0 else '',caliperBodyClearanceMm=qa.mm(dc),
        caliperClosestBodyPositionMm=audit.center(B[kc]) if kc>=0 else '',**checks[spin]))
   del bt,ct
 write('role12_by_group.csv',role_rows)
 qa.save('audit.json',A)

 anomalies=[]
 compliant=[]
 for r in read('format_anomalies.csv'):
  if r['kind'].startswith('role12'):
   g=int(r['group'])
   if 1<=g<=4:
    r['kind']='role12_misuse';anomalies.append(r)
   else:
    r['kind']='role12_compliant';compliant.append(r)
  else:anomalies.append(r)
 if compliant:write('role12_retained.csv',compliant)
 write('format_anomalies.csv',anomalies)

 if not reuse:
  write('tyre_sweep_supplement.csv',et);write('mechanical_sweep_supplement.csv',em)

 ranges={
  'general':(-220.,220.),
  'realistic':REAL,
  'smallBump':(0.,35.)}
 A['travelRanges']={k:dict(minMm=v[0],maxMm=v[1]) for k,v in ranges.items()}
 qa.save('audit.json',A)

 def tag(rows,source):
  out=[]
  for r in rows:
   x=dict(r)
   for k in ['source','withinGenericSweep','withinEstimatedRealTravel']:x.pop(k,None)
   b=float(x['bumpMm'])
   x.update(source=source,withinGenericSweep=int(-220<=b<=220),
     withinEstimatedRealTravel=int(REAL[0]<=b<=REAL[1]))
   out.append(x)
  return out

 data={}
 for kind in ['tyre','mechanical']:
  original=tag(read(kind+'_sweep.csv'),'original')
  extra=tag(read(kind+'_sweep_supplement.csv'),'supplement')
  write(kind+'_sweep.csv',original)
  write(kind+'_sweep_supplement.csv',extra)
  data[kind]=original+extra
  write(kind+'_sweep_realistic.csv',[r for r in data[kind] if r['withinEstimatedRealTravel']])

  out=[]
 tests=[
  ('tyre','tyreBodyPairs','surfaceClearanceMm','closestBodyCenterMm','intersectionBodyCenterMm'),
  ('rotatingBody','rotatingNonTyreBodyPairs','rotatingBodyClearanceMm','rotatingClosestBodyPositionMm','rotatingBodyPositionMm'),
  ('caliperBody','caliperBodyPairs','caliperBodyClearanceMm','caliperClosestBodyPositionMm','caliperBodyPositionMm'),
  ('caliperWheel','caliperWheelPairs','caliperWheelClearanceMm','caliperWheelPositionMm','caliperWheelPositionMm')]
 for rng,(lo,hi) in ranges.items():
  for lod in ['near','far','all']:
   for g in ['1','2','3','4','all']:
    for name,c,d,dp,cp in tests:
     rows=data['tyre' if name=='tyre' else 'mechanical']
     rr=[r for r in rows if lo-1e-6<=float(r['bumpMm'])<=hi+1e-6 and (rng!='general' or r['source']=='original') and (lod=='all' or r['lod']==lod) and (g=='all' or r['group']==g)]
     if not rr:continue
     hits=[r for r in rr if int(r[c])>0]
     low=min(rr,key=lambda r:float(r[d]))
     separate=[r for r in rr if int(r[c])==0]
     sep=min(separate,key=lambda r:float(r[d])) if separate else None
     ex=hits[0] if hits else None
     out.append(dict(range=rng,lod=lod,group=g,wheel=rr[0]['wheel'] if g!='all' else '全部',test=name,
       poses=len(rr),hitPoses=len(hits),intersectionPairs=sum(int(r[c]) for r in rr),
       maxPairs=max(int(r[c]) for r in rr),minClearanceMm=float(low[d]),
       minYawDeg=low['yawDeg'],minBumpMm=low['bumpMm'],minSpinDeg=low['spinDeg'],
       minPositionMm=(cp and low[cp]) if int(low[c])>0 else low[dp],
       minNonIntersectingClearanceMm=float(sep[d]) if sep else '',
       exampleHit=audit.js(dict(lod=ex['lod'],wheel=ex['wheel'],yawDeg=ex['yawDeg'],bumpMm=ex['bumpMm'],positionMm=ex[cp])) if ex else ''))
 write('range_comparison.csv',out)
 print('supplement poses',len(read('tyre_sweep_supplement.csv')),'seconds',round(time.time()-start,2))
if __name__=='__main__':main()
