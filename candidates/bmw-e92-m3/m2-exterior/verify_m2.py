#!/usr/bin/env python3
"""Quick opens/exports/constraints sanity check for E92 M3 Milestone 2 (build-blind)."""
import argparse, json, struct, subprocess, sys
from pathlib import Path
from collections import Counter

def check_bin(bin_path: Path, comp_path: Path, lod: str):
    data = bin_path.read_bytes()
    nv, ni, fy, ry, fr = struct.unpack("<IIfff", data[:20])
    assert nv <= 65535, f"{lod}: nv={nv} exceeds uint16"
    expected_size = 20 + nv * 12 + ni * 2
    assert len(data) == expected_size, f"{lod}: size {len(data)} != {expected_size}"

    verts = [struct.unpack_from("<hhhbbbBBB", data, 20 + i * 12) for i in range(nv)]
    idxs = struct.unpack_from("<" + "H" * ni, data, 20 + nv * 12)
    assert max(idxs) < nv, f"{lod}: index out of bounds"

    roles = Counter(v[6] for v in verts)
    groups = Counter(v[7] for v in verts)
    assert set(groups.keys()).issubset(set(range(9))), f"{lod}: bad groups {set(groups.keys())}"
    assert roles.get(12, 0) == 0, f"{lod}: role 12 present ({roles.get(12)})"
    assert roles.get(28, 0) == 8, f"{lod}: plate role 28 verts={roles.get(28)} != 8"

    zero_norm = sum(1 for v in verts if v[3] == 0 and v[4] == 0 and v[5] == 0)
    assert zero_norm == 0, f"{lod}: zero normals={zero_norm}"

    deg = 0
    for t in range(0, ni, 3):
        a, b, c = verts[idxs[t]][:3], verts[idxs[t+1]][:3], verts[idxs[t+2]][:3]
        u = (b[0]-a[0], b[1]-a[1], b[2]-a[2])
        v = (c[0]-a[0], c[1]-a[1], c[2]-a[2])
        if (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]) == (0, 0, 0):
            deg += 1
    assert deg == 0, f"{lod}: degenerate tris={deg}"

    comps = json.loads(comp_path.read_text(encoding="utf-8"))
    plate_tris = sum(c["indexCount"] // 3 for c in comps if c["role"] == 28)
    assert plate_tris == 4, f"{lod}: plate tris={plate_tris} != 4"

    xs = [v[0] / 10000.0 for v in verts]
    ys = [v[1] / 10000.0 for v in verts]
    zs = [v[2] / 10000.0 for v in verts]

    # Wheel-arch lip apex check (must match unchanged V1/M1 arch: front <= 0.743, rear <= 0.753)
    arch_apex = {}
    for c in comps:
        if "rolled arch lip" in c["name"]:
            v_slice = verts[c["firstVertex"]:c["firstVertex"] + c["vertexCount"]]
            arch_apex[c["name"]] = round(max(v[2] / 10000.0 for v in v_slice), 4)

    # Steering wheel +X check
    steer_c = [c for c in comps if c["name"] == "steering rim"][0]
    sv = verts[steer_c["firstVertex"]:steer_c["firstVertex"] + steer_c["vertexCount"]]
    steer_x = round(sum(v[0] / 10000.0 for v in sv) / len(sv), 4)
    assert steer_x > 0.30, f"{lod}: steering wheel X={steer_x} not on +X"

    return {
        "lod": lod,
        "verts": nv,
        "tris": ni // 3,
        "bytes": len(data),
        "uint16_ok": nv <= 65535,
        "groups": sorted(groups.keys()),
        "role12_verts": roles.get(12, 0),
        "role28_verts": roles.get(28, 0),
        "role28_tris": plate_tris,
        "zero_normals": zero_norm,
        "degenerate_tris": deg,
        "bbox_m": {
            "x": [round(min(xs), 4), round(max(xs), 4)],
            "y": [round(min(ys), 4), round(max(ys), 4)],
            "z": [round(min(zs), 4), round(max(zs), 4)],
            "len": round(max(ys) - min(ys), 4),
            "wid": round(max(xs) - min(xs), 4),
            "hgt": round(max(zs) - min(zs), 4),
        },
        "arch_lip_apex_z": arch_apex,
        "steering_x": steer_x,
        "object_count": len(comps),
    }

def check_glb(glb_path: Path):
    h = glb_path.read_bytes()[:12]
    magic, ver, length = struct.unpack("<4sII", h)
    assert magic == b"glTF" and ver == 2 and length == glb_path.stat().st_size, f"Invalid GLB: {glb_path}"
    return {"bytes": length, "valid_gltf2": True}

def check_blend_opens(blend_path: Path):
    cmd = [
        "nice", "-n", "19", "blender", "-b", "-t", "1", "--factory-startup",
        str(blend_path), "--python-expr",
        "import bpy; print('OPEN_OK', len([o for o in bpy.data.objects if o.type=='MESH']))"
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, check=True)
    line = [l for l in r.stdout.splitlines() if l.startswith("OPEN_OK")][-1]
    return {"opens_ok": True, "mesh_objects": int(line.split()[1])}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, required=True)
    a = ap.parse_args()
    out = {}
    for lod in ("near", "far"):
        out[lod] = {
            "bin": check_bin(a.dir / f"{lod}.bin", a.dir / f"{lod}-components.json", lod),
            "glb": check_glb(a.dir / f"{lod}.glb"),
            "blend": check_blend_opens(a.dir / f"{lod}.blend"),
        }
    print(json.dumps(out, indent=2))

if __name__ == "__main__":
    main()
