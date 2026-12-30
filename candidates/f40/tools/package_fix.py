#!/usr/bin/env python3
"""把 F40 候選網格寫入 candidate/f40-grok 的遊戲封裝；保留其他車輛資料。"""
import argparse, hashlib, json, struct, subprocess, tempfile
from pathlib import Path
import numpy as np
from build_fix import ROOT, REPO, NAMES, decode

BASE='6f4e82f95481a1f1e4507478b2afa3917fc6cd7a'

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

def remove_entry(s,objname,key):
 obj,a,b=parse_obj(s,objname)
 section=s[a:b]
 token=json.dumps(key)+':'
 if token not in section:return s
 i=section.index(token)
 _,end=json.JSONDecoder().raw_decode(section[i+len(token):])
 j=i+len(token)+end
 if section[j:j+1]==',':j+=1
 elif section[i-1:i]==',':i-=1
 section=section[:i]+section[j:]
 return s[:a]+section+s[b:]

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument('--check',action='store_true')
 args=ap.parse_args()
 branch=subprocess.check_output(['git','-C',str(REPO),'branch','--show-current'],text=True).strip()
 if branch!='candidate/f40-grok':raise SystemExit('只能在 candidate/f40-grok 寫入遊戲封裝：'+branch)
 packages=base('packages.js').decode()
 index=base('index.html').decode()
 manifest=parse_obj(packages,'manifest')[0]
 outputs={}
 for lod,name in NAMES.items():
  key=('media/car' if lod=='near' else 'media/far')+'16.bin'
  folder,offset,length=manifest[key]
  original=base(folder)
  new=(ROOT/'media'/name).read_bytes()
  baseline=(ROOT/'baseline'/f'f40_{lod}.bin').read_bytes()
  if new==baseline:
   outputs[folder]=original
   continue
  entries=sorted([(k,v) for k,v in manifest.items() if v[0]==folder],key=lambda kv:kv[1][1])
  # 僅允許連續、無空隙的封裝，避免改變其他資料。
  cursor=0
  rebuilt=bytearray()
  encoded=new
  if key in parse_obj(packages,'meshRecords')[0]:
   encoded,record=pack(new)
   packages=replace_entry(packages,'meshRecords',key,record)
  for k,v in entries:
   assert v[1]==cursor,(k,v,cursor)
   content=encoded if k==key else original[v[1]:v[1]+v[2]]
   nv=[folder,len(rebuilt),len(content)]
   rebuilt.extend(content)
   cursor+=v[2]
   if nv!=v:packages=replace_entry(packages,'manifest',k,nv)
  assert cursor==len(original)
  outputs[folder]=bytes(rebuilt)
  version=hashlib.sha256(outputs[folder]).hexdigest()[:16]
  packages=replace_entry(packages,'versions',folder,f'{folder}?v={version}')
 outputs['packages.js']=packages.encode()
 oldver=hashlib.sha256(base('packages.js')).hexdigest()[:16]
 newver=hashlib.sha256(outputs['packages.js']).hexdigest()[:16]
 assert f'packages.js?v={oldver}' in index
 outputs['index.html']=index.replace(f'packages.js?v={oldver}',f'packages.js?v={newver}').encode()
 for name,data in outputs.items():
  path=REPO/name
  if args.check:
   if path.read_bytes()!=data:raise SystemExit('封裝不一致：'+name)
  else:path.write_bytes(data)
 # 用正式封裝重新讀出，確認與候選檔一致。
 with tempfile.TemporaryDirectory(prefix='f40-pack-check-') as td:
  subprocess.run(['node',str(ROOT/'tools/extract.mjs'),str(REPO),td,'--current'],check=True,stdout=subprocess.DEVNULL)
  for lod,name in NAMES.items():
   if (Path(td)/(lod+'.bin')).read_bytes()!=(ROOT/'media'/name).read_bytes():
    raise SystemExit('封裝內容與候選檔不一致：'+name)
 print('遊戲封裝與候選檔一致')

if __name__=='__main__':
 main()
