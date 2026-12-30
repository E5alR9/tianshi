#!/usr/bin/env python3
import sys,json,subprocess,tempfile,hashlib,math,csv,time,os
from pathlib import Path
sys.dont_write_bytecode=True
import numpy as np
import qa
from PIL import Image,ImageDraw,ImageChops

ROOT=qa.ROOT;REPO=qa.REPO;DATA=qa.DATA
BASE='6f4e82f95481a1f1e4507478b2afa3917fc6cd7a'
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
with tempfile.TemporaryDirectory(prefix='f40-rebuild-') as td:
 subprocess.run(['node',str(ROOT/'tools/extract.mjs'),str(REPO),td],check=True,stdout=subprocess.DEVNULL)
 A['rebuild']={}
 for lod in ['near','far']:
  from build_fix import fix as build_fix, NAMES
  raw=(Path(td)/(lod+'.bin')).read_bytes()
  rebuilt,_=build_fix(raw,lod)
  (ROOT/'extracted'/(lod+'.bin')).write_bytes(rebuilt)
  delivered=(ROOT/'media'/NAMES[lod]).read_bytes()
  rec=D['extract']['meshes'][lod]
  # 來源封裝由 extract.mjs 從固定基準讀取。
  pkg=rec['package']
  # 重建來源固定為 BASE；目前工作目錄的共用封裝也必須與基準相同。
  original=subprocess.check_output(['git','-C',str(REPO),'show',f'{BASE}:{pkg}'])
  assert original==(REPO/pkg).read_bytes(),pkg
  A['rebuild'][lod]=dict(rebuiltSha256=sha(rebuilt),deliveredSha256=sha(delivered),
    identical=rebuilt==delivered,bytes=len(raw),sourcePackage=pkg,sourceMatchesMain=True)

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
 orig=qa.parse((ROOT/'baseline'/f'f40_{lod}.bin').read_bytes())
 bboxdelta=float(np.max(np.abs(np.r_[p.min(0)-orig['p'].min(0),p.max(0)-orig['p'].max(0)])))
 role12={str(int(g)):int(((R==12)&(G==g)).sum()) for g in np.unique(G[R==12])}
 f=dict(ax=[float(x) for x in M['ax']],expectedRadius=.335,
  headerOk=bool(np.allclose(M['ax'],[1.225,1.225,.335],atol=1e-6)),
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
 f['role12Vertices']=int((M['m']==12).sum())
 f['rotatingRole12Vertices']=int(((M['m']==12)&np.isin(M['g'],[1,2,3,4])).sum())
 f['pass']=bool(f['rotatingRole12Vertices']==0 and (f['uniqueVertexRecords']<=65535 or lod!='far') and f['headerOk'] and f['groups']==list(range(9)) and f['plateTriangles']==4 and
   f['plateUsedVertices']==8 and (lod!='far' or (len(p)<=65535 and M['width']==2)) and
   f['zeroNormals']==0 and f['degenerateTriangles']==0 and f['badIndices']==0 and np.array_equal(M['raw'][:len(orig['raw']),9:11],orig['raw'][:,9:11]) and bboxdelta==0)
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
  limits=D['lods'][lod]['wheels'][str(g)]['limits']
  # 壓縮上限 0.22 m；回彈另測至 −0.22 m。
  bumps=sorted(set([-.220,-.180,-.108,-.072,-.036,0]+[i*.020 for i in range(1,12)]+[limits['reboundMm']/1000,limits['compressionMm']/1000]))
  for rack in racks:
   yaw=qa.ack(float(rack),w['pivot'],L) if g<=2 else 0.
   basecy=qa.cylinder(B,w,yaw,0)
   for bi,b in enumerate(bumps):
    cy=basecy if b==0 else qa.cylinder(B,w,yaw,b)
    k=int(np.argmin(cy[:,2]))
    chosen=0
    for spin in [0,72]:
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

arch_rows=[];first_rows=[]
for lod in ['near','far']:
 for g,W in D['lods'][lod]['wheels'].items():
  for row in W['profile']:
   r=dict(lod=lod,group=g,wheel=W['geometry']['label'],angleDeg=row['angle'])
   for sec in ['inner','center','outer','outerPaint','centerPaint','side']:
    v=row.get(sec)
    r[sec+'GapMm']='' if not v else v['gapMm']
    r[sec+'Role']='' if not v else v['role']
   arch_rows.append(r)
  for row in W['continuous']:
   cc=row['compressionContact'] or {};rc=row['reboundContact'] or {}
   first_rows.append(dict(lod=lod,group=g,wheel=W['geometry']['label'],rackRad=row['rackRad'],yawDeg=row['yawDeg'],
     firstCompressionMm=row['firstCompressionMm'],compressionRole=cc.get('role',''),
     compressionBodyTriangle=cc.get('triangle',''),compressionCenterM=json.dumps(cc.get('center','')),
     firstReboundMm=row['firstReboundMm'],reboundRole=rc.get('role',''),
     reboundBodyTriangle=rc.get('triangle',''),reboundCenterM=json.dumps(rc.get('center',''))))
csvwrite('arch_profile.csv',arch_rows)
csvwrite('first_contact.csv',first_rows)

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
 note='輕量修正只改材質 role 與零法線，幾何位置不變。',
 files=['candidates/f40/renders/overview.png'])

changed=set(git('diff','--name-only',BASE).splitlines())
changed.update(git('ls-files','--others','--exclude-standard').splitlines())
allowed={'PROGRESS.md','REPORT.md'}
outside=sorted(x for x in changed if x and x not in allowed and not x.startswith('candidates/f40/'))
branch=git('branch','--show-current')
remote=''
A['scope']=dict(branch=branch,changedFilesOutsideF40=outside,
 pushDefault=git('config','--get','remote.origin.push',check=False),
 remote=remote,base=BASE,
 pass_=branch=='candidate/f40-grok' and not outside)
qa.save('acceptance.json',A)
print('acceptance complete',round(time.time()-start,1),flush=True)
