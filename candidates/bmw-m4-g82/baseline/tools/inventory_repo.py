#!/usr/bin/env python3
"""Read-only inventory of the existing game M4 and specification comparison."""
import os,sys
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
sys.dont_write_bytecode=True
from pathlib import Path
import json,re,hashlib,subprocess,csv,base64,struct,tempfile
import numpy as np
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
sys.path.insert(0,str(HERE))
import arch_sweep as a

def mm(x):return round(float(x)*1000,2)
def balanced(s,start):
    stack=[];quote=None;i=start
    pairs={'{':'}','[':']','(':')'}
    while i<len(s):
        c=s[i]
        if quote:
            if ord(c)==92:i+=2;continue
            if c==quote:quote=None
        elif c in ('"',"'",chr(96)):quote=c
        elif c in pairs:stack.append(pairs[c])
        elif stack and c==stack[-1]:
            stack.pop()
            if not stack:return s[start:i+1]
        i+=1
    raise ValueError('Unbalanced literal')

def node(code,data):
    p=subprocess.run(['node','-e',code],input=json.dumps(data),text=True,capture_output=True,check=True)
    return json.loads(p.stdout)

def literals(xs):
    return node("const fs=require('fs'),vm=require('vm');const x=JSON.parse(fs.readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(x.map(s=>vm.runInNewContext('('+s+')',Object.create(null),{timeout:1000}))));",xs)

def main():
 out=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else BASE
 out.mkdir(parents=True,exist_ok=True)
 pk=(ROOT/'packages.js').read_text()
 lits=[balanced(pk,re.search(r'\b'+n+r'\s*=\s*\{',pk).end()-1) for n in ('manifest','meshRecords')]
 roster_files=('track.js','practice-worker.js')
 for f in roster_files:
  s=(ROOT/f).read_text();lits.append(balanced(s,re.search(r'const carlist\s*=\s*\[',s).end()-1))
 manifest,records,*cars=literals(lits)
 cid=next(i for i,c in enumerate(cars[0]) if c[0]=='M4' and 'G82' in c[2])
 fields=['name','trim','style','drive','speed','acc','grip','color','radius','driftBias','pitch','paintName','replica']
 rosters=[]
 for f,cs in zip(roster_files,cars):
  s=(ROOT/f).read_text();idx=s.index("['M4',")
  rosters.append(dict(file=f,line=s[:idx].count('\n')+1,carId=next(i for i,c in enumerate(cs) if c[0]=='M4' and 'G82' in c[2]),fleetSize=len(cs),values=dict(zip(fields,cs[cid]))))
 def packed(k):
  f,o,n=manifest[k]
  with open(ROOT/f,'rb') as h:h.seek(o);b=h.read(n)
  if len(b)!=n:raise ValueError('Short read '+k)
  return b
 ph=packed('media/physics0.bin').decode('utf8')
 m=re.search(r'\{id:'+str(cid)+r',name:"M4 ',ph)
 if not m:raise ValueError('M4 physics missing')
 physics=literals([balanced(ph,m.start())])[0]
 hulls=[]
 for h in physics.pop('hulls'):
  p=np.array(h).reshape(-1,3)
  hulls.append(dict(vertices=len(p),minM=p.min(0).tolist(),maxM=p.max(0).tolist()))
 dk=[f'media/{p}{cid}.bin' for p in ('car','far','cinema')]
 dk=[k for k in dk if k in manifest]
 items=[dict(data=base64.b64encode(packed(k)).decode(),record=records.get(k)) for k in dk]
 code="""const fs=require('fs'),vm=require('vm');const x=JSON.parse(fs.readFileSync(0,'utf8'));
 const pk=fs.readFileSync(x.packages,'utf8'),s=pk.indexOf('function unpackMesh'),e=pk.indexOf('// Keep packed geometry',s);
 const unpack=vm.runInNewContext(pk.slice(s,e)+';unpackMesh',{Uint8Array,DataView,Math,Error});
 process.stdout.write(JSON.stringify(x.items.map(i=>{const b=Buffer.from(i.data,'base64');return Buffer.from(i.record?unpack(new Uint8Array(b),...i.record):b).toString('base64')})));"""
 decoded=node(code,dict(packages=str(ROOT/'packages.js'),items=items))
 meshes={}
 for k,d in zip(dk,decoded):
  b=base64.b64decode(d)
  n,c=struct.unpack_from('<II',b);ax=struct.unpack_from('<fff',b,8)
  raw=np.frombuffer(b,dtype=np.uint8,count=n*12,offset=20).reshape(n,12)
  p=raw[:,:6].copy().view('<i2').astype(float)/10000
  idx=np.frombuffer(b,dtype='<u4' if len(b)==20+n*12+c*4 else '<u2',count=c,offset=20+n*12)
  u=np.unique(idx);lo,hi=p[u].min(0),p[u].max(0)
  wheels={}
  for g in range(1,5):
   w=p[u[(raw[u,10]==g)&(raw[u,9]==10)]]
   if len(w):
    wl,wh=w.min(0),w.max(0);cen=(wl+wh)/2
    wheels[str(g)]=dict(centerMm=[mm(x) for x in cen],radiusMm=mm(np.hypot(w[:,1]-cen[1],w[:,2]-cen[2]).max()),widthMm=mm(wh[0]-wl[0]))
  meshes[k]=dict(package=manifest[k],decodedBytes=len(b),sha256=hashlib.sha256(b).hexdigest(),vertices=n,triangles=c//3,
   axlesMm=[mm(x) for x in ax],sizeLWHmm=[mm(hi[1]-lo[1]),mm(hi[0]-lo[0]),mm(hi[2]-lo[2])],
   boundsMm=[[mm(x) for x in lo],[mm(x) for x in hi]],role12Vertices=int((raw[u,9]==12).sum()),wheels=wheels)
 media={k:v for k,v in manifest.items() if re.search(r'(?:^|/)(?:car|far|cinema|aft|dl|dr|show|tail|tl|tr)'+str(cid)+r'\.|(?:finish|grid)/[012]?'+f'{cid:02d}'+r's?\.',k)}
 refs=[]
 for f in sorted(ROOT.iterdir()):
  if f.suffix not in ('.js','.html','.vert','.frag'):continue
  for ln,l in enumerate(f.read_text(errors='replace').splitlines(),1):
   for q in re.finditer('BMW · G82|G82|M4 COMP',l):
    refs.append(dict(file=f.name,line=ln,column=q.start()+1,context=l[max(0,q.start()-40):q.start()+100]))
 inv=dict(rosters=rosters,physics=dict(container=manifest['media/physics0.bin'],line=ph[:m.start()].count('\n')+1,
   column=m.start()-ph.rfind('\n',0,m.start()),**physics,hulls=hulls),
   physicsM4Names=re.findall(r'name:"([^"]*(?:M4|G82)[^"]*)"',ph),meshes=meshes,media=media,references=refs)
 (out/'repo-inventory.json').write_text(json.dumps(inv,indent=2,ensure_ascii=False)+'\n')
 H={v:json.loads((BASE/v/'data/measurement.json').read_text())['lods'].get('near') if (BASE/v/'data/measurement.json').exists() else None for v in ('stock','widebody')}
 spec=json.loads((BASE/'official_specs.json').read_text())
 W=physics['wheels']
 def hv(fn,v):return fn(H[v]) if H[v] else None
 actual={
 'length':mm(physics['length']),'width':mm(physics['width']),'height':mm(physics['height']),
 'wheelbase':mm(W[0]['x']-W[2]['x']),'trackFront':mm(abs(W[0]['z']-W[1]['z'])),'trackRear':mm(abs(W[2]['z']-W[3]['z'])),
 'mass':physics.get('mass'),'drive':physics.get('drive'),'power':physics.get('powerKW'),'torque':physics.get('torqueNm'),
 'speed':rosters[0]['values']['speed'],'frontRadius':mm(W[0]['radius']),'rearRadius':mm(W[2]['radius']),
 'frontTyre':f"{mm(W[0]['width'])} mm 寬",'rearTyre':f"{mm(W[2]['width'])} mm 寬"}
 dims={'length':lambda h:mm(h['fullBounds'][1][1]-h['fullBounds'][0][1]),'width':lambda h:mm(h['fullBounds'][1][0]-h['fullBounds'][0][0]),
 'height':lambda h:mm(h['fullBounds'][1][2]-h['fullBounds'][0][2]),'wheelbase':lambda h:h['wheelbaseMm'],
 'trackFront':lambda h:h['trackFrontMm'],'trackRear':lambda h:h['trackRearMm'],
 'frontOverhang':lambda h:mm(-1.537-h['fullBounds'][0][1]),'rearOverhang':lambda h:mm(h['fullBounds'][1][1]-1.32),
 'frontRadius':lambda h:h['wheels']['FL']['radiusMm'],'rearRadius':lambda h:h['wheels']['RL']['radiusMm']}
 cols=['項目','單位','官方規格','類別','現有遊戲ID15','GPT原廠','GPT寬體','現有減官方','GPT原廠減官方','來源']
 rows=[]
 for s in spec['items']:
  k=s['key'];off=s['value'];ex=actual.get(k)
  vals=[]
  for v in ('stock','widebody'):
   vals.append(hv(dims[k],v) if k in dims else spec.get('handoffTyres',{}).get(v,{}).get(k))
  delta=lambda x:round(x-off,2) if isinstance(x,(float,int)) and isinstance(off,(float,int)) else ''
  f=lambda x:'未定義' if x is None else x
  rows.append(dict(zip(cols,[s['label'],s['unit'],off,s.get('category','官方'),f(ex),f(vals[0]),f(vals[1]),delta(ex),delta(vals[0]),spec['sources'][s.get('source','X')]])))
 with open(out/'spec_comparison.csv','w',newline='',encoding='utf8') as f:
  w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows(rows)
 show=cols[:-1]
 lines=['| '+' | '.join(show)+' |','|'+'---|'*len(show)]+['| '+' | '.join(str(r[c]) for c in show)+' |' for r in rows]
 lines+=['','官方來源：']
 for k,u in spec['sources'].items():lines.append(f'- {k}: {u}')
 lines+=['','GPT 長寬高為 near 完整網格外框，包含後照鏡及空力件；現有遊戲長寬高取自物理定義。寬體為原創設計，無官方規格。現有遊戲 ID15 是後驅遊戲調校；GPT 原廠交接以 M xDrive 為參考。']
 (out/'spec_comparison.md').write_text('\n'.join(lines)+'\n')
 print('\n'.join(lines))
if __name__=='__main__':main()
