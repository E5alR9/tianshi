#!/usr/bin/env python3
"""產生 F40 的整合暫存封裝並驗證；絕不寫入 repo 的共用打包檔。"""
import argparse, hashlib, json, struct, subprocess, tempfile
from pathlib import Path
import numpy as np
from build_fix import ROOT, REPO, decode, fix

BASE='6f4e82f95481a1f1e4507478b2afa3917fc6cd7a'
KEY='media/far16.bin'

def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,msg):
 if not ok:raise SystemExit('驗證失敗：'+msg)

def base(name):
 return subprocess.check_output(['git','-C',str(REPO),'show',f'{BASE}:{name}'])

def encode_length(out,n):
 while n>=255:
  out.append(255);n-=255
 out.append(n)

def pack(data):
 """遊戲使用的 lane delta + LZ 區塊格式。確定性壓縮。"""
 n,c=struct.unpack_from('<II',data,0)
 stride=(len(data)-20-12*n)/c
 assert stride in (2,4)
 stride=int(stride)
 raw=np.frombuffer(data,np.uint8)
 lanes=bytearray(data[:20])
 for start,count,width in [(20,n,12),(20+12*n,c,stride)]:
  block=np.array(raw[start:start+count*width]).reshape(count,width).copy()
  if width!=12:
   previous=np.zeros_like(block)
   previous[1:]=block[:-1]
   block=(block.astype(np.int16)-previous.astype(np.int16)).astype(np.uint8)
  lanes.extend(block.T.copy().tobytes())
 lanes=bytes(lanes)
 out=bytearray()
 table={}
 i=0;literal=0
 size=len(lanes)
 while i+4<=size:
  key=lanes[i:i+4]
  prev=table.get(key,-1)
  table[key]=i
  if prev>=0 and 0<i-prev<=65535:
   length=4
   while i+length<size and lanes[prev+length]==lanes[i+length]:
    length+=1
   lit=lanes[literal:i]
   ll=len(lit);ml=length-4
   out.append((min(ll,15)<<4)|min(ml,15))
   if ll>=15:encode_length(out,ll-15)
   out.extend(lit)
   offset=i-prev
   out.extend((offset&255,offset>>8))
   if ml>=15:encode_length(out,ml-15)
   i+=length
   literal=i
  else:
   i+=1
 if literal<size:
  lit=lanes[literal:]
  out.append(min(len(lit),15)<<4)
  if len(lit)>=15:encode_length(out,len(lit)-15)
  out.extend(lit)
 # 解碼器遇到最後一個壓縮段且後面沒有字面資料時也支援。
 h=2166136261
 for b in data:h=((h^b)*16777619)&0xffffffff
 return bytes(out),[len(data),h]

def parse_obj(s,name):
 start=s.index(name+'=')+len(name)+1
 obj,end=json.JSONDecoder().raw_decode(s[start:])
 return obj,start,start+end

def replace_entry(s,objname,key,value):
 obj,a,b=parse_obj(s,objname)
 section=s[a:b]
 token=json.dumps(key,ensure_ascii=False)+':'
 assert section.count(token)==1,(objname,key)
 i=section.index(token)+len(token)
 _,end=json.JSONDecoder().raw_decode(section[i:])
 section=section[:i]+json.dumps(value,ensure_ascii=False,separators=(',',':'))+section[i+end:]
 return s[:a]+section+s[b:]


VERIFY_JS=r"""
const fs=require('fs'),vm=require('vm'),path=require('path'),crypto=require('crypto');
const dir=process.argv[1];
const s=fs.readFileSync(path.join(dir,'packages.js'),'utf8');
function obj(name){const m=new RegExp('(?:const |,)'+name+'=').exec(s);if(!m)throw Error(name);
 const a=m.index+m[0].length;let d=0;
 for(let i=a;i<s.length;i++){if(s[i]==='{')d++;else if(s[i]==='}'&&--d===0)return JSON.parse(s.slice(a,i+1));}
 throw Error(name);}
const manifest=obj('manifest'),records=obj('meshRecords'),versions=obj('versions');
const a=s.indexOf('function unpackMesh('),b=s.indexOf('// Keep packed geometry',a);
if(a<0||b<0)throw Error('找不到遊戲解碼器');
const unpack=vm.runInNewContext(s.slice(a,b)+';unpackMesh');
const bundle=fs.readFileSync(path.join(dir,'Mesh-3.bin'));
const entries=Object.entries(manifest).filter(([k,v])=>v[0]==='Mesh-3.bin').sort((x,y)=>x[1][1]-y[1][1]);
let cursor=0;const result={};
for(const [k,[f,o,n]] of entries){
 if(o!==cursor||n<=0||o+n>bundle.length)throw Error('偏移或長度錯誤 '+k);
 const packed=bundle.subarray(o,o+n);cursor=o+n;
 const raw=records[k]?Buffer.from(unpack(new Uint8Array(packed),...records[k])):packed;
 result[k]={offset:o,packedBytes:n,decodedBytes:raw.length,
  packedSha256:crypto.createHash('sha256').update(packed).digest('hex'),
  decodedSha256:crypto.createHash('sha256').update(raw).digest('hex')};
}
if(cursor!==bundle.length)throw Error('Mesh-3.bin 總長度與 manifest 不符');
const index=fs.readFileSync(path.join(dir,'index.html'),'utf8');
const pv=crypto.createHash('sha256').update(s).digest('hex').slice(0,16);
if(!index.includes('packages.js?v='+pv))throw Error('index.html 的 packages.js 版本不符');
const bv=crypto.createHash('sha256').update(bundle).digest('hex').slice(0,16);
if(versions['Mesh-3.bin']!=='Mesh-3.bin?v='+bv)throw Error('Mesh-3.bin 快取版本不符');
console.log(JSON.stringify(result));
"""

def verify(d):
 p=subprocess.run(['node','-e',VERIFY_JS,str(d)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
 require(p.returncode==0,p.stderr.strip() or '解碼失敗')
 return json.loads(p.stdout)

def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--out',type=Path,help='repo 以外、尚不存在或空的輸出目錄；省略則自動建立暫存目錄')
 ap.add_argument('--source',type=Path,help='整合時讀取此目錄的 Mesh-3.bin、packages.js、index.html；省略則讀取基準 6f4e82f')
 args=ap.parse_args()
 if args.out:
  out=args.out.resolve()
  repo=REPO.resolve()
  require(out!=repo and repo not in out.parents,'輸出目錄不可位於 repo 內')
  require(not out.exists() or (out.is_dir() and not any(out.iterdir())),'輸出目錄必須尚不存在或為空')
  out.mkdir(parents=True,exist_ok=True)
 else:
  out=Path(tempfile.mkdtemp(prefix='f40-integration-')).resolve()
  require(out!=REPO.resolve() and REPO.resolve() not in out.parents,'暫存目錄不可位於 repo 內')

 names=['Mesh-3.bin','packages.js','index.html']
 src={n:((args.source/n).read_bytes() if args.source else base(n)) for n in names}
 packages=src['packages.js'].decode()
 index=src['index.html'].decode()
 before_dir=out/'source'
 before_dir.mkdir()
 for n,b in src.items():(before_dir/n).write_bytes(b)
 before=verify(before_dir)

 manifest=parse_obj(packages,'manifest')[0]
 records=parse_obj(packages,'meshRecords')[0]
 require(KEY in manifest and KEY in records,'找不到 far16 封裝紀錄')
 folder,offset,length=manifest[KEY]
 require(folder=='Mesh-3.bin','far16 不在 Mesh-3.bin')
 require(before[KEY]['decodedSha256']==sha((ROOT/'baseline/f40_far.bin').read_bytes()),
   '來源中的 far16 已不是 6f4e82f 原版，請人工確認')

 candidate=(ROOT/'media/far16.bin').read_bytes()
 expected,_=fix((ROOT/'baseline/f40_far.bin').read_bytes(),'far')
 require(candidate==expected,'candidates/f40/media/far16.bin 與重建結果不同')
 v,idx,stride=decode(candidate)
 require(stride==2 and len(v)<=65535,'far 必須使用 uint16')
 require(not np.any(np.all(v[:,6:9]==0,axis=1)),'far 仍有零法線')
 require(not np.any((v[:,9]==12)&np.isin(v[:,10],[1,2,3,4])),'旋轉件上有 role 12')
 encoded,record=pack(candidate)
 delta=len(encoded)-length
 bundle=src['Mesh-3.bin']
 rebuilt=bundle[:offset]+encoded+bundle[offset+length:]

 for k,val in manifest.items():
  if val[0]!='Mesh-3.bin':continue
  nv=list(val)
  if k==KEY:nv[2]=len(encoded)
  elif val[1]>offset:nv[1]=val[1]+delta
  if nv!=val:packages=replace_entry(packages,'manifest',k,nv)
 packages=replace_entry(packages,'meshRecords',KEY,record)
 packages=replace_entry(packages,'versions','Mesh-3.bin','Mesh-3.bin?v='+sha(rebuilt)[:16])
 oldver=sha(src['packages.js'])[:16]
 newver=sha(packages.encode())[:16]
 require(index.count('packages.js?v='+oldver)==1,'index.html 找不到唯一的 packages.js 版本')
 index=index.replace('packages.js?v='+oldver,'packages.js?v='+newver)
 outputs={'Mesh-3.bin':rebuilt,'packages.js':packages.encode(),'index.html':index.encode()}

 # 先寫入獨立的暫存檔，再以暫存檔所在目錄驗證。
 staged=out/'staged'
 staged.mkdir()
 for n,b in outputs.items():
  (staged/(n+'.tmp')).write_bytes(b)
  (staged/(n+'.tmp')).rename(staged/n)
 (staged/'far16.packed.bin').write_bytes(encoded)
 after=verify(staged)
 require(set(before)==set(after),'Mesh-3.bin 條目集合改變')
 require(after[KEY]['decodedSha256']==sha(candidate),'解出的 far16 不等於候選檔')
 others=[k for k in before if k!=KEY]
 require('media/far19.bin' in others,'缺少 P1 far19')
 for k in others:
  require(before[k]['packedSha256']==after[k]['packedSha256'] and
          before[k]['decodedSha256']==after[k]['decodedSha256'],'其他條目改變：'+k)
  va=parse_obj(packages,'manifest')[0][k]
  require(va[2]==manifest[k][2],'其他條目長度改變：'+k)
  require(parse_obj(packages,'meshRecords')[0].get(k)==records.get(k),'其他條目檢查碼改變：'+k)

 def h(b):return dict(bytes=len(b),sha256=sha(b))
 meta=dict(base=BASE,target='Mesh-3.bin',key=KEY,delta=delta,
  original=dict(offset=offset,packed=h(bundle[offset:offset+length]),decodedSha256=before[KEY]['decodedSha256'],
                decodedBytes=before[KEY]['decodedBytes'],meshRecord=records[KEY]),
  candidate=dict(offset=offset,packed=h(encoded),decoded=h(candidate),meshRecord=record),
  source={n:h(b) for n,b in src.items()},output={n:h(b) for n,b in outputs.items()},
  entriesBefore=before,entriesAfter=after,verifiedUnchanged=others)
 (out/'integration.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(meta,ensure_ascii=False,indent=2))
 print('整合暫存檔已驗證：'+str(staged))

if __name__=='__main__':
 main()
