#!/usr/bin/env python3
"""Verify retained vertex bytes and write combined before/after counts."""
import argparse,csv,json,sys
from pathlib import Path
sys.dont_write_bytecode=True
from meshio import *

def load(p,lod):
 return Model(read_input(p,lod+".bin"),json.loads(read_input(p,lod+"-components.json")))

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--input",type=Path,required=True)
 ap.add_argument("--intermediate",type=Path,required=True)
 ap.add_argument("--final",type=Path,required=True)
 a=ap.parse_args()
 report={};rows=[]
 for lod in ("near","far"):
  before=load(a.input,lod);mid=load(a.intermediate,lod);after=load(a.final,lod)
  assert before.header==after.header
  assert [c["name"] for c in before.components]==[c["name"] for c in after.components]
  retained=0
  for b,f in zip(before.components,after.components):
   bv=before.vertices[b["firstVertex"]:b["firstVertex"]+b["vertexCount"]]
   fv=after.vertices[f["firstVertex"]:f["firstVertex"]+f["vertexCount"]]
   bf=[tuple(i-b["firstVertex"] for i in t) for t in before.faces[b["firstIndex"]//3:(b["firstIndex"]+b["indexCount"])//3]]
   ff=[tuple(i-f["firstVertex"] for i in t) for t in after.faces[f["firstIndex"]//3:(f["firstIndex"]+f["indexCount"])//3]]
   if b["role"]==25:
    assert f["role"]==28 and len(fv)==4 and len(ff)==2
    continue
   expected=[tuple(bv[i] for i in t) for t in bf if not degenerate(bv,t)]
   actual=[tuple(fv[i] for i in t) for t in ff]
   assert expected==actual,b["name"]
   retained+=len(fv)
  cb,cm,ca=counts(before),counts(mid),counts(after)
  assert ca["degenerate_triangles"]==0 and ca["role12_vertices"]==0
  assert ca["role25_vertices"]==0 and ca["role28_vertices"]==8 and ca["role28_triangles"]==4
  assert ca["unique_vertices"]<=65535 and ca["max_index"]<=65535
  report[lod]=dict(before=cb,after_degenerate_cleanup=cm,final=ca,
                   retained_nonplate_vertices=retained,retained_nonplate_data_identical=True)
  for k in cb:
   if isinstance(cb[k],(int,str)) and not isinstance(cb[k],bool):
    rows.append([lod,k,cb[k],cm[k],ca[k]])
 (HERE/"counts.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
 with (HERE/"counts.csv").open("w",newline="",encoding="utf-8") as f:
  w=csv.writer(f,lineterminator=chr(10))
  w.writerow(["lod","metric","before","after_degenerate_cleanup","final"])
  w.writerows(rows)

if __name__=="__main__":main()
