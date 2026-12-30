#!/usr/bin/env python3
"""Lossless I/O for the packed uint16 E92 gameplay mesh. Standard library only."""
import argparse, collections, csv, hashlib, io, json, struct, zipfile
from pathlib import Path

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
V=struct.Struct("<hhhbbbBBB")

class Model:
 def __init__(self, binary, components):
  nv,ni=struct.unpack_from("<II",binary,0)
  if len(binary)!=20+nv*12+ni*2:
   raise ValueError("Expected uint16 packed mesh")
  self.header=binary[8:20]
  self.vertices=[binary[20+i*12:32+i*12] for i in range(nv)]
  idx=struct.unpack_from("<"+str(ni)+"H",binary,20+nv*12)
  self.faces=[tuple(idx[i:i+3]) for i in range(0,ni,3)]
  self.components=components
  self.validate()

 def validate(self):
  if len(self.vertices)>65536:raise ValueError("Too many vertices for uint16")
  end=vend=0
  for c in self.components:
   if c["firstIndex"]!=end or c["firstVertex"]!=vend:
    raise ValueError("Non-contiguous component table")
   faces=self.faces[end//3:(end+c["indexCount"])//3]
   for f in faces:
    for i in f:
     if not 0<=i<len(self.vertices):raise ValueError("Bad index")
     if not vend<=i<vend+c["vertexCount"]:raise ValueError("Index outside its component")
   end+=c["indexCount"];vend+=c["vertexCount"]
  if end!=3*len(self.faces) or vend!=len(self.vertices):
   raise ValueError("Component table does not cover mesh")

 def binary(self):
  idx=[i for f in self.faces for i in f]
  return (struct.pack("<II",len(self.vertices),len(idx))+self.header+
          b"".join(self.vertices)+struct.pack("<"+str(len(idx))+"H",*idx))

 def rebuild(self, transform):
  vertices=[];faces=[];components=[]
  for c in self.components:
   a=c["firstVertex"];b=a+c["vertexCount"]
   vs=self.vertices[a:b]
   fs=[tuple(i-a for i in f) for f in self.faces[c["firstIndex"]//3:(c["firstIndex"]+c["indexCount"])//3]]
   nc=dict(c)
   vs,fs,change=transform(c,vs,fs)
   nc.update(change)
   nc.update(firstVertex=len(vertices),vertexCount=len(vs),firstIndex=len(faces)*3,indexCount=len(fs)*3)
   offset=len(vertices)
   vertices.extend(vs)
   faces.extend(tuple(i+offset for i in f) for f in fs)
   components.append(nc)
  self.vertices=vertices;self.faces=faces;self.components=components
  self.validate()

def unpack(v):return V.unpack(v)

def degenerate(vertices,f):
 if len(set(f))<3:return True
 a,b,c=[unpack(vertices[i])[:3] for i in f]
 u=[b[k]-a[k] for k in range(3)];v=[c[k]-a[k] for k in range(3)]
 cross=(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])
 return cross==(0,0,0)

def counts(m):
 vs=[unpack(v) for v in m.vertices]
 deg=collections.Counter()
 for c in m.components:
  fs=m.faces[c["firstIndex"]//3:(c["firstIndex"]+c["indexCount"])//3]
  n=sum(degenerate(m.vertices,f) for f in fs)
  if n:deg[c["name"]]+=n
 p=[v[:3] for v in vs]
 return dict(vertices=len(vs),unique_vertices=len(set(m.vertices)),triangles=len(m.faces),
  degenerate_triangles=sum(deg.values()),degenerate_by_component=dict(deg),
  role12_vertices=sum(v[6]==12 for v in vs),
  role25_vertices=sum(v[6]==25 for v in vs),
  role25_triangles=sum(vs[f[0]][6]==25 for f in m.faces),
  role28_vertices=sum(v[6]==28 for v in vs),
  role28_triangles=sum(vs[f[0]][6]==28 for f in m.faces),
  max_index=max(i for f in m.faces for i in f),
  zero_normals=sum(v[3:6]==(0,0,0) for v in vs),
  bounds_0_1mm=[[min(x[k] for x in p) for k in range(3)],[max(x[k] for x in p) for k in range(3)]],
  sha256=hashlib.sha256(m.binary()).hexdigest())

def read_input(source,name):
 source=Path(source)
 if source.is_file():
  with zipfile.ZipFile(source) as z:return z.read(name)
 return (source/name).read_bytes()

def run_script(transform,description):
 ap=argparse.ArgumentParser(description=description)
 ap.add_argument("--input",type=Path,default=REPO/"BMW-E92-original-Grok-handoff.zip")
 ap.add_argument("--output",type=Path,required=True)
 ap.add_argument("--counts",type=Path)
 a=ap.parse_args()
 src=a.input.resolve();out=a.output.resolve()
 if src==out or out==src.parent and src.is_file() or (src.is_dir() and src in out.parents):
  ap.error("Output must not overwrite or be inside the input")
 # Keep derived private assets local by requiring this checkout's ignored folder,
 # unless the output is outside the repository.
 if out==REPO or REPO in out.parents:
  local=REPO/"local-fixed"
  if out!=local and local not in out.parents:
   ap.error("Within the repository, output must be under local-fixed/")
  local.mkdir(exist_ok=True)
  (local/".gitignore").write_text("*\n",encoding="utf-8")
 out.mkdir(parents=True,exist_ok=True)
 report={}
 for lod in ("near","far"):
  m=Model(read_input(src,lod+".bin"),json.loads(read_input(src,lod+"-components.json")))
  before=counts(m)
  state={}
  def apply(c,vs,fs):return transform(c,vs,fs,state)
  m.rebuild(apply)
  after=counts(m)
  if after["role12_vertices"]:raise ValueError("role 12 is forbidden")
  if after["zero_normals"]:raise ValueError("zero normal")
  (out/(lod+".bin")).write_bytes(m.binary())
  (out/(lod+"-components.json")).write_text(json.dumps(m.components,indent=2)+"\n",encoding="utf-8")
  report[lod]=dict(before=before,after=after)
  print(lod,json.dumps({k:[before[k],after[k]] for k in
    ("vertices","triangles","degenerate_triangles","role25_vertices","role28_vertices","role28_triangles")}))
 if a.counts:
  a.counts.parent.mkdir(parents=True,exist_ok=True)
  a.counts.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
 return report

