#!/usr/bin/python3
"""Independently parse and verify the delivered CORSA DUE v5 GLB."""
import argparse, hashlib, json, struct, tempfile, shutil
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]

def check(path,binpath):
    raw=Path(path).read_bytes()
    magic,version,total=struct.unpack_from("<4sII",raw)
    assert (magic,version,total)==(b"glTF",2,len(raw))
    chunks={}
    off=12
    while off<len(raw):
        size,kind=struct.unpack_from("<I4s",raw,off)
        assert size%4==0 and off+8+size<=len(raw)
        assert kind not in chunks
        chunks[kind]=raw[off+8:off+8+size]
        off+=8+size
    assert off==len(raw) and set(chunks)=={b"JSON",b"BIN\0"}
    j=json.loads(chunks[b"JSON"]); binary=chunks[b"BIN\0"]
    assert j["asset"]["version"]=="2.0"
    assert len(j["buffers"])==1 and "uri" not in j["buffers"][0]
    assert j["buffers"][0]["byteLength"]==len(binary)

    def acc(i):
        a=j["accessors"][i]
        assert not a.get("normalized",False) and "sparse" not in a
        bv=j["bufferViews"][a["bufferView"]]
        dt=np.dtype({5123:"<u2",5125:"<u4",5126:"<f4"}[a["componentType"]])
        k={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}[a["type"]]
        start=bv.get("byteOffset",0)+a.get("byteOffset",0)
        end=start+a["count"]*k*dt.itemsize
        assert "byteStride" not in bv and start%4==0
        assert end<=bv.get("byteOffset",0)+bv["byteLength"]<=len(binary)
        return np.frombuffer(binary,dt,a["count"]*k,start).reshape(a["count"],k)

    assert len(j["nodes"])==len(j["meshes"])==1
    node=j["nodes"][0]; mesh=j["meshes"][node["mesh"]]
    assert j["scenes"][j.get("scene",0)]["nodes"]==[0]
    assert not any(k in node for k in ("matrix","translation","rotation","scale","children"))
    assert len(mesh["primitives"])==1
    pr=mesh["primitives"][0]
    assert pr.get("mode",4)==4

    b=Path(binpath).read_bytes()
    n,c=struct.unpack_from("<II",b)
    records=np.frombuffer(b,dtype=np.dtype([("p","<i2",(3,)),("n","i1",(3,)),
                         ("role","u1"),("group","u1"),("spare","u1")]),count=n,offset=20)
    width=(len(b)-20-12*n)//c
    assert width in (2,4) and len(b)==20+12*n+width*c
    expected=np.frombuffer(b,dtype="<u2" if width==2 else "<u4",count=c,offset=20+12*n)
    attrs={k:acc(i) for k,i in pr["attributes"].items()}
    assert all(len(a)==n for a in attrs.values())
    indices=acc(pr["indices"]).reshape(-1)
    assert j["accessors"][pr["indices"]]["componentType"]==(5123 if width==2 else 5125)
    assert np.array_equal(indices,expected)
    assert indices.tobytes()==b[20+12*n:]
    assert int(indices.min())>=0 and int(indices.max())<n

    e=records["p"].astype(np.float64)/10000
    pos=attrs["POSITION"]
    expected_pos=np.stack((e[:,0],e[:,2],-e[:,1]),axis=1)
    assert np.isfinite(pos).all()
    assert np.allclose(pos,expected_pos,rtol=0,atol=1e-6)
    pa=j["accessors"][pr["attributes"]["POSITION"]]
    assert np.array_equal(np.array(pa["min"],dtype=np.float32),pos.min(0))
    assert np.array_equal(np.array(pa["max"],dtype=np.float32),pos.max(0))

    for name,key in (("_ROLE","role"),("_GROUP","group"),("_BIN_SPARE","spare")):
        assert np.array_equal(attrs[name][:,0],records[key])
    assert np.array_equal(attrs["_BIN_NORMAL"],records["n"])
    normals=records["n"].astype(np.float64)
    plates=records["role"]==28
    uv=np.zeros((n,2))
    uv[plates]=normals[plates][:,[0,2]]/254+.5
    normals[plates]=np.column_stack((np.zeros(plates.sum()),np.sign(normals[plates,1]),np.zeros(plates.sum())))
    normals/=np.linalg.norm(normals,axis=1)[:,None]
    normals=normals[:,[0,2,1]]*np.array([1,1,-1])
    assert np.allclose(attrs["NORMAL"],normals,rtol=0,atol=1e-6)
    assert np.allclose(np.linalg.norm(attrs["NORMAL"],axis=1),1,rtol=0,atol=1e-6)
    assert np.allclose(attrs["TEXCOORD_0"],uv,rtol=0,atol=1e-6)
    assert set(node["extras"]["role_materials"])=={str(int(r)) for r in np.unique(records["role"])}

    # Reconstruct every byte of the source binary from the delivered GLB.
    restored=np.empty(n,dtype=records.dtype)
    engine=np.column_stack((pos[:,0],-pos[:,2],pos[:,1])).astype(np.float64)
    restored["p"]=np.rint(engine*10000).astype("<i2")
    restored["n"]=attrs["_BIN_NORMAL"].astype("i1")
    restored["role"]=attrs["_ROLE"][:,0]
    restored["group"]=attrs["_GROUP"][:,0]
    restored["spare"]=attrs["_BIN_SPARE"][:,0]
    rebuilt=bytes.fromhex(node["extras"]["source_header_hex"])+restored.tobytes()+indices.tobytes()
    assert rebuilt==b
    digest=hashlib.sha256(b).hexdigest()
    assert node["extras"]["source_sha256"]==digest

    tri=indices.reshape(-1,3)
    r12=records["role"][tri]==12
    rotating=int(np.sum(r12 & np.isin(records["group"][tri],[1,2,3,4])))
    assert rotating==0
    return dict(passed=True,vertices=n,triangles=c//3,indices=c,index_type=f"uint{width*8}",
        meshes=1,primitives=1,vertex_order_identical=True,
        index_buffer_byte_identical=True,
        position_max_error_m=float(np.max(np.abs(pos.astype(np.float64)-expected_pos))),
        normal_max_error=float(np.max(np.abs(attrs["NORMAL"]-normals))),
        role_group_identical=True,role12_rotating=rotating,
        reconstructed_bin_byte_identical=True,source_sha256=digest)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("delivery")
    ap.add_argument("--json",help="Write verification results to this file")
    args=ap.parse_args()
    d=Path(args.delivery)
    with tempfile.TemporaryDirectory(prefix="corsa-due-glb-") as tmp:
        t=Path(tmp)
        (t/"art/cars").mkdir(parents=True)
        staged=t/"art/cars/CORSA-DUE.glb"
        shutil.copyfile(d/"CORSA-DUE.glb",staged)
        result={"glb":check(staged,ROOT/"mesh/v5/car23.bin")}
        for name in ("car23.bin","far23.bin"):
            assert (d/name).read_bytes()==(ROOT/"mesh/v5"/name).read_bytes()
        result["delivered_bins_identical"]=True
        result["staged_path_in_temporary_copy"]="art/cars/CORSA-DUE.glb"
    text=json.dumps(result,indent=2)+"\n"
    if args.json:
        Path(args.json).write_text(text)
    print(text,end="")

if __name__=="__main__":
    main()
