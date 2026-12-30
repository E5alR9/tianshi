#!/usr/bin/env python3
"""Quick opens/exports/dimensions/constraints sanity check for E92 M3 Milestone 5."""
import argparse, json, struct, subprocess
from pathlib import Path
from collections import Counter

def check_bin(bin_path: Path, comp_path: Path, lod: str):
    data = bin_path.read_bytes()
    nv, ni, fy, ry, fr = struct.unpack("<IIfff", data[:20])
    assert nv <= 65535, f"{lod}: nv={nv} exceeds uint16"
    assert len(data) == 20 + nv * 12 + ni * 2
    assert abs(fr - 0.3266) < 1e-4, f"{lod}: header FRONT_R={fr} != 0.3266"

    verts = [struct.unpack_from("<hhhbbbBBB", data, 20 + i * 12) for i in range(nv)]
    idxs = struct.unpack_from("<" + "H" * ni, data, 20 + nv * 12)
    assert max(idxs) < nv

    roles = Counter(v[6] for v in verts)
    groups = Counter(v[7] for v in verts)
    assert set(groups.keys()).issubset(set(range(9)))
    assert roles.get(12, 0) == 0
    assert roles.get(28, 0) == 8
    zero_norm = sum(1 for v in verts if v[3] == 0 and v[4] == 0 and v[5] == 0)
    assert zero_norm == 0

    deg = 0
    for t in range(0, ni, 3):
        a, b, c = verts[idxs[t]][:3], verts[idxs[t+1]][:3], verts[idxs[t+2]][:3]
        u = (b[0]-a[0], b[1]-a[1], b[2]-a[2])
        v = (c[0]-a[0], c[1]-a[1], c[2]-a[2])
        if (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]) == (0, 0, 0):
            deg += 1
    assert deg == 0

    comps = json.loads(comp_path.read_text(encoding="utf-8"))
    plate_tris = sum(c["indexCount"] // 3 for c in comps if c["role"] == 28)
    assert plate_tris == 4
    fog_objs = [c["name"] for c in comps if "fog" in c["name"].lower()]
    assert len(fog_objs) == 0

    def cv(pred):
        out = []
        for c in comps:
            if pred(c):
                out.extend(verts[c["firstVertex"]:c["firstVertex"] + c["vertexCount"]])
        return out

    body_v = cv(lambda c: "mirror" not in c["name"] and "exhaust" not in c["name"] and "plate" not in c["name"] and "badge" not in c["name"])
    roof_v = cv(lambda c: c["name"] == "carbon roof")
    fin_v = cv(lambda c: c["name"] == "roof shark fin")
    f_bump_v = cv(lambda c: c["name"] == "front bumper")
    f_plate_v = cv(lambda c: c["name"] == "front plate")
    f_tyre_v = cv(lambda c: c["name"] == "LF tyre carcass G2")
    r_tyre_v = cv(lambda c: c["name"] == "LR tyre carcass G4")
    steer_v = cv(lambda c: c["name"] == "steering rim")

    body_len_mm = round((max(v[1] for v in body_v) - min(v[1] for v in body_v)) / 10.0, 1)
    body_wid_mm = round((max(v[0] for v in body_v) - min(v[0] for v in body_v)) / 10.0, 1)
    full_wid_mm = round((max(v[0] for v in verts) - min(v[0] for v in verts)) / 10.0, 1)
    roof_hgt_mm = round(max(v[2] for v in roof_v) / 10.0, 1)
    fin_y_m = round(sum(v[1] / 10000.0 for v in fin_v) / len(fin_v), 4)
    front_oh_mm = round((-min(v[1] for v in body_v) / 10.0) - (-fy * 1000.0), 1)
    rear_oh_mm = round((max(v[1] for v in body_v) / 10.0) - (ry * 1000.0), 1)
    chin_z_mm = round(min(v[2] for v in f_bump_v) / 10.0, 1)
    f_tyre_r_m = round((max(v[2] for v in f_tyre_v) - min(v[2] for v in f_tyre_v)) / 20000.0, 4)
    r_tyre_r_m = round((max(v[2] for v in r_tyre_v) - min(v[2] for v in r_tyre_v)) / 20000.0, 4)
    assert abs(f_tyre_r_m - 0.3266) <= 0.0005, f"{lod}: front tyre R={f_tyre_r_m}"
    assert abs(r_tyre_r_m - 0.3346) <= 0.0005, f"{lod}: rear tyre R={r_tyre_r_m}"

    fp_y = min(v[1] for v in f_plate_v) / 10.0
    fb_near = [v[1] / 10.0 for v in f_bump_v if abs(v[0]) <= 1550 and 3400 <= v[2] <= 4350]
    plate_clear_mm = round(min(fb_near) - fp_y, 2)

    arch_apex = {}
    for c in comps:
        if "rolled arch lip" in c["name"]:
            vs = verts[c["firstVertex"]:c["firstVertex"] + c["vertexCount"]]
            arch_apex[c["name"]] = round(max(v[2] / 10000.0 for v in vs), 4)

    steer_x = round(sum(v[0] / 10000.0 for v in steer_v) / len(steer_v), 4)
    assert steer_x > 0.30

    return {
        "lod": lod,
        "verts": nv,
        "tris": ni // 3,
        "bytes": len(data),
        "uint16_ok": nv <= 65535,
        "header_front_r_m": round(fr, 4),
        "tyre_radii_m": {"front": f_tyre_r_m, "rear": r_tyre_r_m},
        "groups": sorted(groups.keys()),
        "role12_verts": roles.get(12, 0),
        "role28_verts": roles.get(28, 0),
        "role28_tris": plate_tris,
        "zero_normals": zero_norm,
        "degenerate_tris": deg,
        "fog_objects": len(fog_objs),
        "measured_mm": {
            "length_body": body_len_mm,
            "wheelbase": round((ry - fy) * 1000.0, 1),
            "front_overhang": front_oh_mm,
            "rear_overhang": rear_oh_mm,
            "width_body_no_mirrors": body_wid_mm,
            "width_with_mirrors": full_wid_mm,
            "height_carbon_roof": roof_hgt_mm,
            "chin_height_z": chin_z_mm,
            "front_tyre_od": round(f_tyre_r_m * 2000.0, 1),
            "rear_tyre_od": round(r_tyre_r_m * 2000.0, 1),
            "front_plate_clearance": plate_clear_mm,
        },
        "shark_fin_y_m": fin_y_m,
        "arch_lip_apex_z": arch_apex,
        "steering_x": steer_x,
        "object_count": len(comps),
    }

def check_glb(glb_path: Path):
    h = glb_path.read_bytes()[:12]
    magic, ver, length = struct.unpack("<4sII", h)
    assert magic == b"glTF" and ver == 2 and length == glb_path.stat().st_size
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
