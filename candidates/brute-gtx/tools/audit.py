#!/usr/bin/env python3
"""BRUTE GTX (ID 21) 唯讀基線量測。只寫入 candidates/brute-gtx/data。"""
import sys, json, csv, hashlib, math, ctypes, time, subprocess
sys.dont_write_bytecode=True
import numpy as np
import qa

ROOT,REPO,DATA=qa.ROOT,qa.REPO,qa.DATA
BASE='6f4e82f95481a1f1e4507478b2afa3917fc6cd7a'
L=qa.LIB
L.tree_new.restype=ctypes.c_void_p
L.tree_new.argtypes=[ctypes.c_void_p,ctypes.c_int]
L.tree_free.argtypes=[ctypes.c_void_p]
L.tree_query.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_int,ctypes.c_void_p,ctypes.c_int,ctypes.c_double,ctypes.c_void_p]

def sha(b):return hashlib.sha256(b).hexdigest()
def js(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def center(t):return js([qa.mm(x) for x in t.mean(0)])
def csvwrite(name,rows):
 with open(DATA/name,'w',newline='',encoding='utf-8') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

class Tree:
 def __init__(self,T):
  self.T=qa.arr(T).reshape(-1,3,3)
  self.h=L.tree_new(qa.ptr(self.T),len(self.T))
 def query(self,A,dist=True):
  A=qa.arr(A).reshape(-1,3,3)
  h=np.zeros(len(self.T),np.int32);o=np.zeros(4,np.float64)
  L.tree_query(self.h,qa.ptr(A),len(A),qa.ptr(h),int(dist),0.5,qa.ptr(o))
  return int(o[0]),h,float(o[1]),int(o[2]),int(o[3])
 def __del__(self):
  if getattr(self,'h',None):
   L.tree_free(self.h);self.h=None

def manifest():
 s=(REPO/'packages.js').read_text()
 return json.JSONDecoder().raw_decode(s[s.index('const manifest=')+15:])[0]

def section(man,key):
 f,o,n=man[key]
 with open(REPO/f,'rb') as fh:
  fh.seek(o);return fh.read(n)

def specs():
 result={}
 node=r"""
const fs=require('fs'),vm=require('vm'),out={};
for(const f of ['track.js','practice-worker.js']){
 const s=fs.readFileSync(process.argv[1]+'/'+f,'utf8'),a=s.indexOf('const carlist=[');
 const cars=vm.runInNewContext(s.slice(s.indexOf('[',a),s.indexOf('].map(',a)+1));
 const i=cars.findIndex(c=>c[0]==='BRUTE'&&c[1]==='GTX');
 out[f]={i,definition:cars[i],v8:cars.findIndex(c=>c[0]==='BRUTE'&&c[1]==='V8')};
}
console.log(JSON.stringify(out));
"""
 result['lists']=json.loads(subprocess.check_output(['node','-e',node,str(REPO)],text=True))
 for f,v in result['lists'].items():
  assert v['i']==21,(f,v)
 man=manifest()
 pb=section(man,'media/physics0.bin');s=pb.decode('utf8')
 i=s.index('name:"BRUTE GTX"');i=s.rfind('{id:',0,i)
 part=s[i:s.index(',hulls:',i)]
 converted=subprocess.check_output(['node','-e',"console.log(JSON.stringify(require('vm').runInNewContext('('+process.argv[1]+'})')))",part],text=True)
 spec=json.loads(converted)
 result['physicsSpec']=spec
 result['physicsSha256']=sha(pb)
 result['physicsEvidence']={}
 import re
 patterns={
  'suspension':r'c\.addWheel\(EI\(j\.x,V,j\.z\).*?c\.setWheelMaxSuspensionTravel\(Z,\.22\)',
  'steering':r'UB=g=>\.52-\.28\*nA\(Math\.abs\(g\)/45,0,1\)',
  'limits':r'let j=a\.wheels\[Z\],v=Z<2\?a\.frontFrequency.*?restLength|let j=a\.wheels\[Z\],v=Z<2\?a\.frontFrequency[^;]*?K=\.25\+9\.81/\(4\*O\)',
 }
 for k,pat in patterns.items():
  m=re.search(pat,s);assert m,k
  result['physicsEvidence'][k]=m.group()
 result['classicEvidence']={}
 for f in ['track.js','practice-worker.js']:
  lines=(REPO/f).read_text().splitlines()
  hits=[]
  for n,l in enumerate(lines,1):
   if any(k in l for k in ['c.heave=limit(','const rack=','c.rack=mix(','c.lean=mix(']):
    hits.append(dict(line=n,text=l.strip()))
  result['classicEvidence'][f]=hits
  assert any('-.105,.072' in h['text'] for h in hits)
 travel={}
 for axle,key in [('front','frontFrequency'),('rear','rearFrequency')]:
  freq=spec[key]
  stiffness=38*(freq/1.55)**2
  rest=.25+9.81/(4*stiffness)
  loaded=.25  # 模型靜止輪心；硬點為 j.y+.25
  travel[axle]=dict(restLengthM=rest,loadedLengthM=loaded,
      droopM=loaded-rest,compressionM=loaded-(rest-.22),totalM=.22)
 result['travel']=travel
 return result

def steering(f,w,wheelbase):
 if f==0:return 0.,0.
 inner=f*.52
 sign=1 if f>0 else -1
 xi=sign*abs(w['pivot'])
 t=math.tan(inner)
 rack=math.atan(t/(1+xi*t/wheelbase))
 return rack,qa.ack(rack,w['pivot'],wheelbase)

def cylinder_at(B,w,yaw,b):
 ww=dict(w);d=w['cx']-w['pivot']
 ww['pivot']=w['pivot']+math.cos(yaw)*d
 ww['hy']=w['hy']+math.sin(yaw)*d
 return qa.cylinder(B,ww,yaw,b)

def format_check(M,spec):
 p,I=M['p'],M['I'];raw=M['raw'];T=p[I]
 N=raw[:,6:9].view(np.int8)
 zero=np.all(N==0,axis=1)
 area=np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1)/2
 plate=np.any(M['m'][I]==28,axis=1)
 pv=np.unique(I[plate])
 deg=np.flatnonzero(area<1e-12)
 f=dict(ax=[float(x) for x in M['ax']],vertices=len(p),triangles=len(M['originalIndices']),
  uniqueVertexRecords=int(len(np.unique(raw.view('V12').ravel()))),
  uniquePositions=int(len(np.unique(raw[:,:6].copy().view('V6').ravel()))),
  indexBits=M['width']*8,maxIndex=int(M['originalIndices'].max()),
  groups=[int(x) for x in np.unique(M['g'])])
 f.update(
  groupVertices={str(int(g)):int((M['g']==g).sum()) for g in np.unique(M['g'])},
  groupTriangles={str(int(g)):int((M['G']==g).sum()) for g in np.unique(M['G'])},
  plateTriangles=int(plate.sum()),plateAllVertices=int((M['m']==28).sum()),plateUsedVertices=len(pv),
  plateFrontVertices=int((p[pv,1]<0).sum()),plateRearVertices=int((p[pv,1]>0).sum()),
  zeroNormalsAll=int(zero.sum()),zeroNormalsPlate=int((zero&(M['m']==28)).sum()),
  zeroNormalsNonPlate=int((zero&(M['m']!=28)).sum()),
  zeroNormalDetails={f'g{g}/role{r}':int((zero&(M['g']==g)&(M['m']==r)).sum())
    for g in np.unique(M['g'][zero]) for r in np.unique(M['m'][zero&(M['g']==g)])},
  degenerateTriangles=len(deg),
  degenerateDetails={f'g{g}/role{r}':int(((M['G'][deg]==g)&(M['R'][deg]==r)).sum())
    for g in np.unique(M['G'][deg]) for r in np.unique(M['R'][deg][M['G'][deg]==g])},
  badIndices=M['badIndices'],unusedVertices=int(len(p)-len(np.unique(I))),
  mixedGroupTriangles=int(np.any(M['g'][I]!=M['g'][I[:,0,None]],axis=1).sum()),
  role12Vertices=int((M['m']==12).sum()),role12Triangles=int(np.any(M['m'][I]==12,axis=1).sum()),
  role12Groups={str(int(g)):int(((M['m']==12)&(M['g']==g)).sum()) for g in np.unique(M['g'][M['m']==12])},
  bboxMin=p.min(0).round(4).tolist(),bboxMax=p.max(0).round(4).tolist(),
  bboxSize=(p.max(0)-p.min(0)).round(4).tolist(),sha256=sha(M['bytes']),
  roundtripExact=qa.write(M)==M['bytes'])
 expected=[spec['wheels'][0]['x'],-spec['wheels'][2]['x'],spec['wheels'][0]['y']+spec['originHeight']]
 f['expectedFromPhysics']=[float(x) for x in expected]
 f['headerDeltaMm']=[qa.mm(a-b) for a,b in zip(M['ax'],expected)]
 f['headerOk']=bool(np.allclose(M['ax'],expected,atol=.001))
 return f

def main():
 start=time.time()
 benchmark='--benchmark' in sys.argv
 S=specs()
 ext=json.loads((ROOT/'extracted/extractor.json').read_text()) if (ROOT/'extracted/extractor.json').exists() else json.loads((ROOT/'extracted/extract.json').read_text())
 man=manifest()
 result=dict(base=BASE,specs=S,extract=ext,format={},wheels={},performance={})
 models={lod:qa.load(lod) for lod in ['near','far']}
 # engine.js: far uses base.halfWidth from near whenever near is loaded.
 nearHalf=models['near']['engineHalfTrack']
 tyre_rows=[];mech_rows=[];arch_rows=[];first_rows=[];fallback_rows=[]
 anomalies=[]
 retained=[]
 for lod,M in models.items():
  p,I,G,R=M['p'],M['I'],M['G'],M['R'];T=p[I]
  f=format_check(M,S['physicsSpec'])
  # Bbox delta against the immutable baseline Git tree.
  rec=ext['meshes'][lod]
  current=(REPO/rec['package']).read_bytes()
  original=subprocess.check_output(['git','-C',str(REPO),'show',f"{BASE}:{rec['package']}"])
  assert current==original,'Input package differs from baseline'
  f['bboxDeltaMm']=0.0
  f['inputPackageMatchesBaseline']=True
  if lod=='near':
   orig=qa.parse(original[rec['offset']:rec['offset']+rec['packedBytes']])
   f['bboxDeltaMm']=qa.mm(np.max(np.abs(np.r_[p.min(0)-orig['p'].min(0),p.max(0)-orig['p'].max(0)])))
  f['pass']=bool(f['headerOk'] and f['groups']==list(range(9)) and f['plateTriangles']==4 and
    f['plateUsedVertices']==8 and (lod!='far' or (len(p)<=65535 and M['width']==2)) and
    f['zeroNormalsNonPlate']==0 and f['degenerateTriangles']==0 and f['badIndices']==0 and
    not np.any((M['m']==12)&np.isin(M['g'],[1,2,3,4])) and f['mixedGroupTriangles']==0)
  result['format'][lod]=f
  N=M['raw'][:,6:9].view(np.int8)
  for i in np.flatnonzero((M['m']==12)&~np.isin(M['g'],[1,2,3,4])):
   retained.append(dict(lod=lod,kind='role12_compliant',index=int(i),group=int(M['g'][i]),role=12,positionMm=js([qa.mm(x) for x in p[i]])))
  for i in np.flatnonzero(np.all(N==0,axis=1)|((M['m']==12)&np.isin(M['g'],[1,2,3,4]))):
   anomalies.append(dict(lod=lod,kind='role12_misuse' if M['m'][i]==12 else 'zero_normal',index=int(i),
     group=int(M['g'][i]),role=int(M['m'][i]),positionMm=js([qa.mm(x) for x in p[i]])))
  area=np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1)/2
  for i in np.flatnonzero(area<1e-12):
   anomalies.append(dict(lod=lod,kind='degenerate_triangle',index=int(i),group=int(G[i]),role=int(R[i]),positionMm=center(T[i])))

  body_ids=np.flatnonzero(G==0);body=T[body_ids];BR=R[body_ids]
  BB=qa.bounds(body)
  result['wheels'][lod]={}
  for g,w0 in M['wheels'].items():
   w=dict(w0)
   w['pivot']=w['sign']*nearHalf
   axle='front' if g<=2 else 'rear'
   lim=S['travel'][axle]
   hub=np.array([w['pivot'],w['hy'],w['hz']])
   wheel=T[G==g];wr=R[G==g];cal=T[G==g+4]
   # Spatial prefilter with 0.55 m margin, sufficient for distance cap 0.5 m.
   reach=max(float(np.hypot(x[:,0]-hub[0],x[:,1]-hub[1]).max()) for x in [wheel.reshape(-1,3),cal.reshape(-1,3)]) if len(cal) else .5
   margin=reach+.55
   sel=(BB[:,3]>=hub[0]-margin)&(BB[:,0]<=hub[0]+margin)&(BB[:,4]>=hub[1]-margin)&(BB[:,1]<=hub[1]+margin)&(BB[:,5]>=w['hz']-.3-margin)&(BB[:,2]<=w['hz']+.3+margin)
   B=qa.arr(body[sel]);Br=BR[sel];Bid=body_ids[sel]
   bt=Tree(B)
   wb=float(sum(M['ax'][:2]))
   fractions=list(np.linspace(-1,1,9)) if g<=2 else [0.]
   bumps=sorted(set(round(float(x),8) for x in [
      -.105,lim['droopM'],-.030,0,.035,.070,.105,.135,lim['compressionM'],.180,.220]))
   spins=[0,60]
   if benchmark:fractions=[0.];bumps=[0.];spins=[0]

   # Caliper and wheel share steering and suspension. Caliper does not spin,
   # so its relation to the rotating wheel depends only on spin.
   caltree=Tree(cal)
   calcheck={}
   for spin in spins:
    P=qa.transform(wheel,hub,spin=math.radians(spin))
    n,h,d,k,first=caltree.query(P,True)
    nt=caltree.query(P[wr==10],False)[0]
    calcheck[spin]=dict(pairs=n,tyrePairs=nt,clearanceMm=qa.mm(d),
      roles=qa.hist_roles(h,R[G==g+4]),
      position=center(cal[first]) if first>=0 else (center(cal[k]) if k>=0 else ''))

   for ff in fractions:
    fsteer=float(ff)
    rack,yaw=steering(fsteer,w,wb) if g<=2 else (0.,0.)
    cy0=cylinder_at(B,w,yaw,0)
    up,ku=qa.first(cy0,0);down,kd=qa.first(cy0,1)
    first_rows.append(dict(lod=lod,group=g,wheel=w['label'],innerCommandRad=round(fsteer*.52,5),
      rackRad=round(rack,5),yawDeg=round(math.degrees(yaw),3),
      firstCompressionMm=0 if up<0 else ('' if up>1e8 else qa.mm(up)),
      compressionRole=int(Br[ku]) if up<1e8 else '',
      compressionTriangle=int(Bid[ku]) if up<1e8 else '',
      compressionCenterMm=center(B[ku]) if up<1e8 else '',
      firstReboundMm=0 if down<0 else ('' if down>1e8 else -qa.mm(down)),
      reboundRole=int(Br[kd]) if down<1e8 else '',
      reboundCenterMm=center(B[kd]) if down<1e8 else ''))
    for b in bumps:
     cy=cy0 if b==0 else cylinder_at(B,w,yaw,b)
     env=cy[:,2]
     overlap=np.flatnonzero(env<=1e-9)
     C=qa.transform(cal,hub,yaw,b)
     nc,hc,dc,kc,fc=bt.query(C,True)
     for spin in spins:
      P=qa.transform(wheel,hub,yaw,b,spin=math.radians(spin))
      nt,ht,dt,kt,ft=bt.query(P[wr==10],True)
      nm,hm,dm,km,fm=bt.query(P[wr!=10],True)
      base=dict(lod=lod,group=g,wheel=w['label'],
        innerCommandRad=round(fsteer*.52,5),rackRad=round(rack,5),yawDeg=round(math.degrees(yaw),3),
        bumpMm=round(b*1000,3),spinDeg=spin,
        withinRigidPhysics=int(lim['droopM']-1e-7<=b<=lim['compressionM']+1e-7))
      tyre_rows.append(dict(**base,tyreBodyPairs=nt,tyreBodyRoles=js(qa.hist_roles(ht,Br)),
        intersectionBodyTriangle=int(Bid[ft]) if ft>=0 else '',
        intersectionBodyCenterMm=center(B[ft]) if ft>=0 else '',
        surfaceClearanceMm=qa.mm(dt),closestBodyTriangle=int(Bid[kt]) if kt>=0 else '',
        closestBodyRole=int(Br[kt]) if kt>=0 else '',
        closestBodyCenterMm=center(B[kt]) if kt>=0 else '',
        envelopeOverlapTriangles=len(overlap),
        envelopeMaxRadialOverlapMm=qa.mm(-float(env[overlap].min())) if len(overlap) else 0,
        envelopeRoles=js({str(int(r)):int((Br[overlap]==r).sum()) for r in np.unique(Br[overlap])})))
      cc=calcheck[spin]
      mech_rows.append(dict(**base,rotatingNonTyreBodyPairs=nm,rotatingBodyRoles=js(qa.hist_roles(hm,Br)),
        rotatingBodyPositionMm=center(B[fm]) if fm>=0 else '',
        rotatingBodyClearanceMm=qa.mm(dm),
        rotatingClosestBodyPositionMm=center(B[km]) if km>=0 else '',
        caliperBodyPairs=nc,caliperBodyRoles=js(qa.hist_roles(hc,Br)),
        caliperBodyPositionMm=center(B[fc]) if fc>=0 else '',
        caliperBodyClearanceMm=qa.mm(dc),
        caliperClosestBodyPositionMm=center(B[kc]) if kc>=0 else '',
        caliperWheelPairs=cc['pairs'],caliperTyrePairs=cc['tyrePairs'],
        caliperWheelRoles=js(cc['roles']),caliperWheelClearanceMm=cc['clearanceMm'],
        caliperWheelPositionMm=cc['position']))
   if benchmark:
    print('benchmark',lod,g,round(time.time()-start,2),flush=True)
    print(tyre_rows[-1]);print(mech_rows[-1])
    return
   archsel=(BB[:,3]>=min(w['xlo'],w['pivot'])-.4)&(BB[:,0]<=max(w['xhi'],w['pivot'])+.4)&(BB[:,4]>=w['hy']-.8)&(BB[:,1]<=w['hy']+.8)&(BB[:,5]>=w['hz']-.8)&(BB[:,2]<=w['hz']+1)
   prof=qa.profile(M,w,body[archsel],BR[archsel])
   for row in prof:
    r=dict(lod=lod,group=g,wheel=w['label'],angleDeg=row['angle'])
    for sec in ['inner','center','outer','outerPaint','centerPaint','side']:
     v=row.get(sec);r[sec+'GapMm']='' if not v else v['gapMm'];r[sec+'Role']='' if not v else v['role']
    arch_rows.append(r)

   # Far-only fallback: before near loads, the engine uses the far mesh's own pivot.
   if lod=='far' and g<=2:
    wf=dict(w0);hf=np.array([wf['pivot'],wf['hy'],wf['hz']])
    for ff in [-1,-.5,0,.5,1]:
     rack,yaw=steering(ff,wf,wb)
     for b in [lim['droopM'],0,.070,lim['compressionM'],.220]:
      P=qa.transform(wheel,hf,yaw,b)
      nt,ht,dt,kt,ft=bt.query(P[wr==10],True)
      nm=bt.query(P[wr!=10],False)[0]
      nc=bt.query(qa.transform(cal,hf,yaw,b),False)[0]
      fallback_rows.append(dict(lod='far_only',group=g,wheel=w['label'],pivotX=round(wf['pivot'],5),
        innerCommandRad=round(ff*.52,5),yawDeg=round(math.degrees(yaw),3),bumpMm=round(b*1000,3),
        tyreBodyPairs=nt,tyreRoles=js(qa.hist_roles(ht,Br)),
        tyrePositionMm=center(B[ft]) if ft>=0 else (center(B[kt]) if kt>=0 else ''),
        tyreClearanceMm=qa.mm(dt),rotatingNonTyreBodyPairs=nm,caliperBodyPairs=nc))
   result['wheels'][lod][str(g)]=w
   print(lod,w['label'],round(time.time()-start,2),'s',flush=True)
   csvwrite('tyre_sweep.csv',tyre_rows);csvwrite('mechanical_sweep.csv',mech_rows)

 assets=[]
 for k,(pkg,o,n) in man.items():
  if k.rsplit('/',1)[-1].split('.')[0] in [f'{prefix}21' for prefix in ['car','far','aft','dl','dr','show','tail','tl','tr']] or k in [
      'media/finish/021.webp','media/finish/121.webp','media/finish/221.webp',
      'media/grid/021.mp4','media/grid/121.mp4','media/grid/221.mp4',
      'media/grid/021s.bin','media/grid/121s.bin','media/grid/221s.bin']:
   assets.append(dict(key=k,package=pkg,offset=o,bytes=n,sha256=sha(section(man,k))))
 result['assets']=assets
 result['images']=qa.textures(21)
 card=(REPO/'card21.webp').read_bytes();result['cardSha256']=sha(card)
 near,far=models['near']['p'],models['far']['p']
 result['nearFarBboxDeltaMm']=[qa.mm(x) for x in np.r_[far.min(0)-near.min(0),far.max(0)-near.max(0)]]
 csvwrite('arch_profile.csv',arch_rows);csvwrite('first_contact.csv',first_rows)
 csvwrite('far_only_sweep.csv',fallback_rows);csvwrite('format_anomalies.csv',anomalies);csvwrite('role12_retained.csv',retained)
 result['performance']=dict(seconds=round(time.time()-start,2))
 qa.save('audit.json',result)
 print('complete',result['performance'],flush=True)

if __name__=='__main__':
 main()
