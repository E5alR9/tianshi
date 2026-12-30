#!/usr/bin/python3
"""Export CORSA DUE v5 directly to GLB without changing topology."""
import argparse, hashlib, json, struct
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SOURCE_COMMIT = "d8abb12d682c74f85f939d2a27823b05419074c2"
DT = np.dtype([("p", "<i2", (3,)), ("normal", "i1", (3,)),
               ("role", "u1"), ("group", "u1"), ("spare", "u1")])

# Preview colors only; these do not add or change game materials.
COLORS = {
 1:(107,173,211),2:(35,58,79),3:(48,48,54),4:(55,58,65),5:(30,31,35),
 6:(190,194,200),7:(140,145,153),8:(235,240,225),9:(190,35,30),
 10:(38,38,42),11:(120,120,125),12:(230,91,38),13:(240,140,30),
 14:(35,38,45),15:(100,135,160),16:(43,43,46),19:(65,65,65),
 20:(55,55,60),25:(45,45,48),26:(55,55,60),27:(150,153,160),28:(220,220,210)
}

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def read_bin(path):
    b = Path(path).read_bytes()
    n, c = struct.unpack_from("<II", b, 0)
    ax = list(struct.unpack_from("<fff", b, 8))
    assert c % 3 == 0
    if len(b) == 20 + 12*n + 2*c:
        typ = "<u2"
    elif len(b) == 20 + 12*n + 4*c:
        typ = "<u4"
    else:
        raise ValueError(f"Invalid mesh size: {path}")
    v = np.frombuffer(b, DT, n, 20)
    idx = np.frombuffer(b, typ, c, 20 + 12*n).reshape(-1, 3)
    assert len(idx) and int(idx.max()) < n
    return dict(b=b, v=v, idx=idx, ax=ax, n=n)

def to_gltf(a):
    a = np.asarray(a)
    return np.column_stack((a[:,0], a[:,2], -a[:,1])).astype("<f4")

def decoded(m):
    v = m["v"]
    p = (v["p"].astype(np.float64) / 10000).astype("<f4")
    raw = v["normal"].astype(np.float64)
    plate = v["role"] == 28
    n = raw.copy()
    n[plate] = 0
    n[plate,1] = np.sign(raw[plate,1])
    length = np.linalg.norm(n, axis=1)
    assert np.all(length > 0)
    n = (n / length[:,None]).astype("<f4")
    uv = np.zeros((len(v),2), dtype="<f4")
    # coach.vert: plate corners encode texture coordinates in normal x/z.
    uv[plate,0] = raw[plate,0] / 127.0 * .5 + .5
    uv[plate,1] = raw[plate,2] / 127.0 * .5 + .5
    return p, n, uv

def linear(c):
    c = c / 255.0
    return c / 12.92 if c <= .04045 else ((c+.055)/1.055) ** 2.4

def material(role):
    col = [linear(c) for c in COLORS.get(int(role),(150,150,150))] + [1.0]
    return dict(name=f"role_{int(role):02d}", doubleSided=True,
                extras={"role":int(role)},
                pbrMetallicRoughness=dict(baseColorFactor=col,
                    metallicFactor=.6 if role in (6,7,11,27) else (.25 if role == 1 else .05),
                    roughnessFactor=.25 if role in (1,2,6,7,14,15) else .5))

def write_glb(src, dst):
    m = read_bin(src)
    v, idx = m["v"], m["idx"]
    p, n, uv = decoded(m)
    blob = bytearray()
    views, accessors = [], []

    def add(a, typ, component, target, bounds=False):
        while len(blob) % 4:
            blob.append(0)
        data = a.tobytes()
        views.append(dict(buffer=0, byteOffset=len(blob), byteLength=len(data), target=target))
        blob.extend(data)
        ac = dict(bufferView=len(views)-1, componentType=component, count=len(a), type=typ)
        if bounds:
            ac.update(min=a.min(axis=0).tolist(), max=a.max(axis=0).tolist())
        accessors.append(ac)
        return len(accessors)-1

    gp, gn = to_gltf(p), to_gltf(n)
    roles = sorted(int(r) for r in np.unique(v["role"]))
    mats = [material(r) for r in roles]
    colors = np.ones((len(v),3), dtype="<f4")
    for r, mat in zip(roles,mats):
        colors[v["role"] == r] = mat["pbrMetallicRoughness"]["baseColorFactor"][:3]

    attrs = {
        "POSITION":add(gp,"VEC3",5126,34962,True),
        "NORMAL":add(gn,"VEC3",5126,34962),
        "TEXCOORD_0":add(uv,"VEC2",5126,34962),
        "COLOR_0":add(colors,"VEC3",5126,34962),
        "_ROLE":add(v["role"].astype("<f4"),"SCALAR",5126,34962),
        "_GROUP":add(v["group"].astype("<f4"),"SCALAR",5126,34962),
        "_BIN_NORMAL":add(v["normal"].astype("<f4"),"VEC3",5126,34962),
        "_BIN_SPARE":add(v["spare"].astype("<f4"),"SCALAR",5126,34962),
    }
    wide = idx.dtype.itemsize == 4
    indices = add(idx.astype("<u4" if wide else "<u2").reshape(-1),
                  "SCALAR",5125 if wide else 5123,34963)
    meta = dict(vehicle_index=23, source_commit=SOURCE_COMMIT,
                source_file="candidates/corsa-due/mesh/v5/"+Path(src).name,
                source_sha256=sha(src), lod="near",
                front_axle_m=m["ax"][0], rear_axle_m=m["ax"][1], wheel_radius_m=m["ax"][2],
                source_header_hex=m["b"][:20].hex(),
                coordinates="glTF meters, Y-up, +Z forward; glTF=(engine.x, engine.z, -engine.y)",
                role_materials={str(r):mat for r,mat in zip(roles,mats)})
    # A single primitive keeps the complete original index buffer, including
    # triangle order, because the source triangles interleave roles and groups.
    doc = dict(asset=dict(version="2.0",generator="CORSA DUE direct v5 bin exporter"),
               scene=0, scenes=[dict(nodes=[0])],
               nodes=[dict(name="CORSA DUE",mesh=0,extras=meta)],
               meshes=[dict(name="CORSA_DUE_near",primitives=[dict(
                   attributes=attrs,indices=indices,material=0,mode=4)])],
               materials=[dict(name="CORSA_DUE_vertex_colors",doubleSided=True,
                   pbrMetallicRoughness=dict(baseColorFactor=[1,1,1,1],
                                             metallicFactor=.1,roughnessFactor=.5))],
               accessors=accessors,bufferViews=views,buffers=[dict(byteLength=0)])
    while len(blob)%4:
        blob.append(0)
    doc["buffers"][0]["byteLength"] = len(blob)
    js = json.dumps(doc,separators=(",",":"),ensure_ascii=False).encode("utf8")
    js += b" " * ((-len(js))%4)
    total = 12+8+len(js)+8+len(blob)
    out = (struct.pack("<4sII",b"glTF",2,total) +
           struct.pack("<I4s",len(js),b"JSON") + js +
           struct.pack("<I4s",len(blob),b"BIN\0") + blob)
    Path(dst).write_bytes(out)

def outside_repo(out):
    out = Path(out).resolve()
    repo = ROOT.parent.parent.resolve()
    if out == repo or repo in out.parents:
        raise ValueError("Private delivery must be outside the repository")
    return out

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("output",help="Private delivery directory outside the repository")
    args=ap.parse_args()
    out=outside_repo(args.output)
    out.mkdir(parents=True,exist_ok=True)
    src=ROOT/"mesh/v5"
    write_glb(src/"car23.bin",out/"CORSA-DUE.glb")
    for name in ("car23.bin","far23.bin"):
        (out/name).write_bytes((src/name).read_bytes())
    print(out/"CORSA-DUE.glb")

if __name__=="__main__":
    main()
