#!/usr/bin/env python3
import sys,json,subprocess,tempfile,hashlib,math,csv,time,os
from pathlib import Path
sys.dont_write_bytecode=True
import numpy as np
import qa
import build
from PIL import Image,ImageDraw,ImageChops

ROOT=qa.ROOT;REPO=qa.REPO;DATA=qa.DATA
BASE='7104ab9fa16b1f8a2e1c9ae71b407ffef2698b89'
SYNCED='6f4e82f95481a1f1e4507478b2afa3917fc6cd7a'
def sha(b):return hashlib.sha256(b).hexdigest()
def git(*args,check=True):
 p=subprocess.run(['git','-C',str(REPO),*args],capture_output=True,text=True)
 if check and p.returncode:raise RuntimeError(p.stderr)
 return p.stdout.strip()

def csvwrite(name,rows):
 with open(DATA/name,'w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0].keys()))
  w.writeheader();w.writerows(rows)

start=time.time()
D=json.loads((DATA/'qa.json').read_text())
A={'base':BASE}
with tempfile.TemporaryDirectory(prefix='p1-rebuild-') as td:
 subprocess.run(['node',str(ROOT/'tools/extract.mjs'),str(REPO),td],check=True,stdout=subprocess.DEVNULL)
 A['rebuild']={}
 for lod in ['near','far']:
  raw=(Path(td)/(lod+'.bin')).read_bytes()
  rebuilt,_=build.build(raw,lod)
  (ROOT/'extracted'/(lod+'_built.bin')).write_bytes(rebuilt)
  delivered=(ROOT/'output'/f'p1_{lod}.bin').read_bytes()
  rec=D['extract']['meshes'][lod]
  # Compare the input package with the fixed original main tree.
  pkg=rec['package']
  original=subprocess.check_output(['git','-C',str(REPO),'show',f'{BASE}:{pkg}'])
  assert hashlib.sha256(original).digest()==hashlib.sha256((REPO/pkg).read_bytes()).digest(),pkg
  A['rebuild'][lod]=dict(rebuiltSha256=sha(rebuilt),deliveredSha256=sha(delivered),
    identical=rebuilt==delivered==qa.load(lod)['bytes'],bytes=len(raw),sourcePackage=pkg,sourceMatchesMain=True)

A['format']={}
tire_rows=[];mech_rows=[]
summary={}
for lod in ['near','far']:
 M=qa.load(lod);p=M['p'];I=M['I'];G=M['G'];R=M['R']
 T=p[I];body=qa.arr(T[G==0]);BR=R[G==0];BB=qa.bounds(body)
 normals=M['raw'][:,6:9].view(np.int8)
 area=np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1)/2
 plate=(G==0)&(R==28)
 plateverts=np.unique(I[plate]);allplate=np.flatnonzero(M['m']==28)
 # Original baseline delivered file is the unchanged main mesh; compare bbox.
 orig=qa.parse((ROOT/'baseline'/f'p1_{lod}.bin').read_bytes())
 bboxdelta=float(np.max(np.abs(np.r_[p.min(0)-orig['p'].min(0),p.max(0)-orig['p'].max(0)])))
 role12={str(int(g)):int(((R==12)&(G==g)).sum()) for g in np.unique(G[R==12])}
 f=dict(ax=[float(x) for x in M['ax']],expectedRadius=.35,
  headerOk=bool(np.allclose(M['ax'],[1.335,1.335,.35],atol=1e-6)),
  groups=[int(x) for x in np.unique(G)],
  plateTriangles=int(plate.sum()),plateUsedVertices=int(len(plateverts)),
  plateFrontVertices=int((p[plateverts,1]<0).sum()),plateRearVertices=int((p[plateverts,1]>0).sum()),
  vertices=len(p),uniqueVertexRecords=int(len(np.unique(M['raw'].view('V12').ravel()))),
  uniquePositions=int(len(np.unique(M['raw'][:,:6].copy().view('V6').ravel()))),
  indexBits=M['width']*8,maxIndex=int(I.max()),
  badIndices=int(((I<0)|(I>=len(p))).sum()),
  zeroNormals=int(np.all(normals==0,axis=1).sum()),degenerateTriangles=int((area<1e-12).sum()),
  bboxDeltaMm=qa.mm(bboxdelta),role12Triangles=role12,
  unusedVertices=int(len(p)-len(np.unique(I))))
 f['pass']=bool(f['headerOk'] and f['groups']==list(range(9)) and f['plateTriangles']==4 and
   f['plateUsedVertices']==8 and (lod!='far' or (len(p)<=65535 and M['width']==2)) and
   f['zeroNormals']==0 and f['degenerateTriangles']==0 and f['badIndices']==0 and all(int(g) in (5,6,7,8) for g in role12) and bboxdelta==0)
 A['format'][lod]=f

 L=float(sum(M['ax'][:2]))
 for g,w in M['wheels'].items():
  hub=np.array([w['pivot'],w['hy'],w['hz']])
  wheel=T[G==g];wr=R[G==g];cal=T[G==g+4]
  tyre=wheel[wr==10];other=wheel[wr!=10];otherr=wr[wr!=10]
  pts=wheel.reshape(-1,3)
  reach=float(np.hypot(pts[:,0]-hub[0],pts[:,1]-hub[1]).max())+.01
  sel=(BB[:,3]>=hub[0]-reach)&(BB[:,0]<=hub[0]+reach)&(BB[:,4]>=hub[1]-reach)&(BB[:,1]<=hub[1]+reach)
  B=qa.arr(body[sel]);Br=BR[sel];Bbb=qa.arr(BB[sel])
  racks=np.linspace(-.52,.52,9) if g<=2 else [0.]
  combined=D['lods'][lod]['wheels'][str(g)]['limits']['compressionMm']/1000
  # Test engineering range; current baseline has no collision-free compression range.
  bumps=[-.072,-.036,0,.025,.050,.075,.105,combined]
  for rack in racks:
   yaw=qa.ack(float(rack),w['pivot'],L) if g<=2 else 0.
   basecy=qa.cylinder(B,w,yaw,0)
   for bi,b in enumerate(bumps):
    cy=basecy if b==0 else qa.cylinder(B,w,yaw,b)
    k=int(np.argmin(cy[:,2]))
    chosen=0
    for spin in [0,60,120]:
     P=qa.transform(wheel,hub,yaw,b,spin=math.radians(spin))
     n,h=qa.intersect(P[wr==10],B,Bbb,True)
     n2,h2=qa.intersect(P[wr!=10],B,Bbb,True)
     ids=np.flatnonzero(h>0)
     if len(ids):
      center=B[ids].mean((0,1))
     else:center=B[k].mean(0)
     c=B[k].mean(0)
     cl=B[k]
     # Closest point on the closest body triangle is approximated below by its clipped radial extent.
     tire_rows.append(dict(lod=lod,group=g,wheel=w['label'],rackRad=round(float(rack),3),
       yawDeg=round(math.degrees(yaw),3),bumpMm=qa.mm(b),spinDeg=spin,
       tyreBodyPairs=n,tyreBodyRoles=json.dumps(qa.hist_roles(h,Br)),
       cylinderClearanceMm=qa.mm(cy[k,2]),closestBodyRole=int(Br[k]),
       closestBodyTriangleCenterMm=json.dumps([qa.mm(x) for x in c]),
       intersectingBodyCenterMm=json.dumps([qa.mm(x) for x in center]) if len(ids) else '',
       chosen=chosen))
     C=qa.transform(cal,hub,yaw,b)
     nc,hc=qa.intersect(C,B,Bbb,True)
     nw,hw=qa.intersect(C,P[wr!=10],None,True)
     nt=qa.intersect(C,P[wr==10])
     mc=B[np.flatnonzero(h2>0)].mean((0,1)) if n2 else None
     mech_rows.append(dict(lod=lod,group=g,wheel=w['label'],rackRad=round(float(rack),3),
       yawDeg=round(math.degrees(yaw),3),bumpMm=qa.mm(b),spinDeg=spin,
       rotatingNonTyreBodyPairs=n2,rotatingBodyRoles=json.dumps(qa.hist_roles(h2,Br)),
       rotatingBodyCenterMm=json.dumps([qa.mm(x) for x in mc]) if mc is not None else '',
       caliperBodyPairs=nc,caliperBodyRoles=json.dumps(qa.hist_roles(hc,Br)),
       caliperOtherWheelPairs=nw,caliperOtherWheelRoles=json.dumps(qa.hist_roles(hw,otherr)),
       caliperTyrePairs=nt))
  print('acceptance',lod,g,round(time.time()-start,1),flush=True)

csvwrite('tyre_sweep.csv',tire_rows)
csvwrite('mechanical_sweep.csv',mech_rows)
for lod in ['near','far']:
 for g in range(1,5):
  tr=[r for r in tire_rows if r['lod']==lod and r['group']==g]
  mr=[r for r in mech_rows if r['lod']==lod and r['group']==g]
  low=min(tr,key=lambda r:r['cylinderClearanceMm'])
  summary[f'{lod}_{g}']=dict(poses=len(tr),
   tyreHitPoses=sum(r['tyreBodyPairs']>0 for r in tr),
   cylinderHitPoses=sum(r['cylinderClearanceMm']<=0 for r in tr),
   maxTyrePairs=max(r['tyreBodyPairs'] for r in tr),
   minClearanceMm=low['cylinderClearanceMm'],minAt=low,
   rotatingBodyHitPoses=sum(r['rotatingNonTyreBodyPairs']>0 for r in mr),
   caliperBodyHitPoses=sum(r['caliperBodyPairs']>0 for r in mr),
   caliperWheelHitPoses=sum((r['caliperOtherWheelPairs']+r['caliperTyrePairs'])>0 for r in mr),
   maxRotatingBodyPairs=max(r['rotatingNonTyreBodyPairs'] for r in mr),
   maxCaliperBodyPairs=max(r['caliperBodyPairs'] for r in mr),
   maxCaliperWheelPairs=max(r['caliperOtherWheelPairs']+r['caliperTyrePairs'] for r in mr))
A['sweepSummary']=summary

A['appearance']=dict(geometryChanged=False,
 note='本階段只修改輪心材質與 far 零法線；圖片為修改前紀錄，待下次驗收更新。',
 files=['candidates/p1/renders/overview.png','candidates/p1/renders/arches.png'])

changed=set(git('diff','--name-only',SYNCED).splitlines())
changed.update(git('ls-files','--others','--exclude-standard').splitlines())
outside=sorted(x for x in changed if x and x!='PROGRESS.md' and not x.startswith('candidates/p1/'))
branch=git('branch','--show-current')
remote=git('ls-remote','--heads','origin',check=False)
A['scope']=dict(branch=branch,changedFilesOutsideP1=outside,
 pushDefault=git('config','--get','remote.origin.push',check=False),
 remote=remote,base=BASE,
 pass_=branch=='candidate/p1-grok' and not outside)
qa.save('acceptance.json',A)
print('acceptance complete',round(time.time()-start,1),flush=True)
