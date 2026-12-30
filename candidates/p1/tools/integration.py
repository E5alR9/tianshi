#!/usr/bin/env python3
"""Write handoff metadata for Dot; never modify shared game packages."""
import hashlib, json, re, subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent
REPO=ROOT.parent.parent
B=json.loads((ROOT/"data/build.json").read_text())
old="7104ab9fa16b1f8a2e1c9ae71b407ffef2698b89"
new="6f4e82f95481a1f1e4507478b2afa3917fc6cd7a"

def manifest(ref):
    s=subprocess.check_output(["git","-C",str(REPO),"show",ref+":packages.js"],text=True)
    return s

def get(s,name):
    i=s.index(name+"={")
    i=s.index("{",i)
    return json.JSONDecoder().raw_decode(s[i:])[0]

out={"mergedMain":new,"originalBase":old,"meshes":{},
     "instructions":"由 Dot 整合。替換下列封包中的 P1 網格；far 可維持 packed 或改為未壓縮，但須同步 manifest、meshRecords、後續資料位移及快取版本。共用封包在本分支未修改。"}
for lod,key,pkg in [("near","media/car19.bin","Start-19.bin"),("far","media/far19.bin","Mesh-3.bin")]:
    versions=[]
    for ref in [old,new]:
        s=manifest(ref)
        blob=subprocess.check_output(["git","-C",str(REPO),"show",ref+":"+pkg])
        versions.append({"packageSha256":hashlib.sha256(blob).hexdigest(),
                         "manifest":get(s,"manifest")[key],
                         "meshRecords":get(s,"meshRecords").get(key),
                         "cacheVersion":get(s,"versions")[pkg]})
    assert versions[0]==versions[1]
    working=(REPO/pkg).read_bytes()
    assert hashlib.sha256(working).hexdigest()==versions[1]["packageSha256"]
    rec=B["lods"][lod]
    out["meshes"][lod]={"key":key,"file":f"candidates/p1/output/p1_{lod}.bin",
        "bytes":rec["bytes"],"sha256":rec["sha256"],"sourceSha256":rec["sourceSha256"],
        "suggestedCacheVersion":pkg+"?v="+rec["sha256"][:16],
        "sourceUnchanged":True,"beforeMerge":versions[0],"afterMerge":versions[1]}
(ROOT/"integration.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+chr(10),encoding="utf8")
print(json.dumps(out,ensure_ascii=False,indent=2))
