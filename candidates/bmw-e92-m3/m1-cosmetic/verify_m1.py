#!/usr/bin/env python3
"""Minimal checks for E92 M3 Cosmetic Milestone 1 (per updated ACCEPTANCE.md division of labor)."""
import argparse, hashlib, json, struct, subprocess, sys
from pathlib import Path

sys.dont_write_bytecode = True
V = struct.Struct("<hhhbbbBBB")

def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def load_bin(bin_path: Path, comp_path: Path):
    raw = bin_path.read_bytes()
    nv, ni, front, rear, radius = struct.unpack_from("<IIfff", raw, 0)
    assert len(raw) == 20 + nv * 12 + ni * 2, f"Bad uint16 binary length: {len(raw)}"
    verts = [V.unpack_from(raw, 20 + i * 12) for i in range(nv)]
    idx = struct.unpack_from(f"<{ni}H", raw, 20 + nv * 12)
    tris = [idx[i:i+3] for i in range(0, ni, 3)]
    comps = json.loads(comp_path.read_text(encoding="utf-8"))
    return dict(nv=nv, ni=ni, header=(round(front, 4), round(rear, 4), round(radius, 4)),
                verts=verts, tris=tris, comps=comps, raw_verts=[raw[20+i*12:32+i*12] for i in range(nv)])

def check_glb(glb_path: Path):
    raw = glb_path.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", raw, 0)
    assert magic == b"glTF" and version == 2 and length == len(raw), f"Invalid GLB: {glb_path}"
    c0_len, c0_type = struct.unpack_from("<I4s", raw, 12)
    assert c0_type == b"JSON"
    gltf = json.loads(raw[20:20+c0_len].decode("utf-8"))
    return dict(bytes=len(raw), meshes=len(gltf.get("meshes", [])), materials=len(gltf.get("materials", [])), sha256=sha256(glb_path))

def check_blend_opens(blend_path: Path):
    code = f"import bpy; bpy.ops.wm.open_mainfile(filepath={str(blend_path)!r}); print('BLEND_OK', len([o for o in bpy.data.objects if o.type=='MESH']))"
    r = subprocess.run(["blender", "-b", "--factory-startup", "--python-expr", code],
                       capture_output=True, text=True, check=True)
    line = next((l for l in r.stdout.splitlines() if l.startswith("BLEND_OK")), None)
    assert line, f"Blender failed to open {blend_path}: {r.stderr}"
    return dict(opens=True, mesh_objects=int(line.split()[1]), bytes=blend_path.stat().st_size, sha256=sha256(blend_path))

def bbox_of(verts):
    return [[round(min(v[k] for v in verts) / 10.0, 2), round(max(v[k] for v in verts) / 10.0, 2)] for k in range(3)]

def check_lod(lod: str, orig_dir: Path, out_dir: Path):
    orig = load_bin(orig_dir / f"{lod}.bin", orig_dir / f"{lod}-components.json")
    cur = load_bin(out_dir / f"{lod}.bin", out_dir / f"{lod}-components.json")

    bad_idx = 0
    end_i = end_v = 0
    for c in cur["comps"]:
        if c["firstIndex"] != end_i or c["firstVertex"] != end_v:
            bad_idx += 1
        for t in cur["tris"][end_i//3:(end_i+c["indexCount"])//3]:
            for i in t:
                if not (end_v <= i < end_v + c["vertexCount"]):
                    bad_idx += 1
        end_i += c["indexCount"]
        end_v += c["vertexCount"]
    if end_i != cur["ni"] or end_v != cur["nv"]:
        bad_idx += 1

    deg = 0
    for a, b, c in cur["tris"]:
        if a == b or b == c or a == c:
            deg += 1
            continue
        pa, pb, pc = cur["verts"][a][:3], cur["verts"][b][:3], cur["verts"][c][:3]
        u = (pb[0]-pa[0], pb[1]-pa[1], pb[2]-pa[2])
        v = (pc[0]-pa[0], pc[1]-pa[1], pc[2]-pa[2])
        if (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]) == (0, 0, 0):
            deg += 1

    zero_n = sum(v[3:6] == (0, 0, 0) for v in cur["verts"])
    groups = sorted({v[7] for v in cur["verts"]})
    role12_total = sum(v[6] == 12 for v in cur["verts"])
    role12_rotating = sum(v[6] == 12 and v[7] in (1, 2, 3, 4) for v in cur["verts"])
    role25_verts = sum(v[6] == 25 for v in cur["verts"])
    role28_verts = sum(v[6] == 28 for v in cur["verts"])
    role28_tris = sum(cur["verts"][t[0]][6] == 28 for t in cur["tris"])

    arch_pairs = [
        ("rolled arch lip", "RF rolled arch lip"),
        ("rolled arch lip.001", "RR rolled arch lip"),
        ("rolled arch lip.002", "LF rolled arch lip"),
        ("rolled arch lip.003", "LR rolled arch lip"),
        ("front fender-1", "RF front fender"),
        ("front fender1", "LF front fender"),
        ("rear quarter-1", "RR rear quarter"),
        ("rear quarter1", "LR rear quarter"),
    ]
    arch_max_diff_mm = 0.0
    for old_n, new_n in arch_pairs:
        oc = next(c for c in orig["comps"] if c["name"] == old_n)
        nc = next(c for c in cur["comps"] if c["name"] == new_n)
        ov = orig["verts"][oc["firstVertex"]:oc["firstVertex"]+oc["vertexCount"]]
        nv_ = cur["verts"][nc["firstVertex"]:nc["firstVertex"]+nc["vertexCount"]]
        ob, nb = bbox_of(ov), bbox_of(nv_)
        for k in range(3):
            for j in range(2):
                arch_max_diff_mm = max(arch_max_diff_mm, abs(ob[k][j] - nb[k][j]))

    steer_c = next(c for c in cur["comps"] if c["name"].startswith("steering rim"))
    steer_v = cur["verts"][steer_c["firstVertex"]:steer_c["firstVertex"]+steer_c["vertexCount"]]
    steer_cx = round(sum(v[0] for v in steer_v) / len(steer_v) / 10.0, 2)

    barrel_bb = {}
    for c in cur["comps"]:
        if "alloy barrel" in c["name"]:
            bv = cur["verts"][c["firstVertex"]:c["firstVertex"]+c["vertexCount"]]
            barrel_bb[str(c["group"])] = bbox_of(bv)[0]

    calipers = [c for c in cur["comps"] if c["group"] in (5, 6, 7, 8)]

    orig_bb = bbox_of(orig["verts"])
    cur_bb = bbox_of(cur["verts"])
    bb_delta = round(max(abs(orig_bb[k][j] - cur_bb[k][j]) for k in range(3) for j in range(2)), 2)

    blend_info = check_blend_opens(out_dir / f"{lod}.blend")
    glb_info = check_glb(out_dir / f"{lod}.glb")

    ok = (
        blend_info["opens"]
        and cur["header"] == (-1.3805, 1.3805, 0.3266)
        and groups == list(range(9))
        and role28_verts == 8 and role28_tris == 4 and role25_verts == 0
        and cur["nv"] <= 65535
        and zero_n == 0 and deg == 0 and bad_idx == 0
        and role12_rotating == 0 and role12_total == 0
        and arch_max_diff_mm == 0.0
        and steer_cx > 300.0
        and len(calipers) == 8
    )
    return dict(
        ok=ok,
        blend=blend_info,
        glb=glb_info,
        bin_sha256=sha256(out_dir / f"{lod}.bin"),
        header=list(cur["header"]),
        vertices=cur["nv"],
        unique_vertices=len(set(cur["raw_verts"])),
        triangles=len(cur["tris"]),
        groups=groups,
        role28_vertices=role28_verts,
        role28_triangles=role28_tris,
        role25_vertices=role25_verts,
        role12_total=role12_total,
        role12_rotating=role12_rotating,
        zero_normals=zero_n,
        degenerate_triangles=deg,
        bad_indices=bad_idx,
        bbox_mm=cur_bb,
        bbox_delta_vs_orig_mm=bb_delta,
        arch_outer_max_diff_mm=arch_max_diff_mm,
        steering_rim_center_x_mm=steer_cx,
        barrel_x_bounds_mm=barrel_bb,
        caliper_parts=[(c["name"], c["role"], c["group"]) for c in calipers],
    )

def check_scope(repo_dir: Path):
    branch = subprocess.run(["git", "-C", str(repo_dir), "branch", "--show-current"],
                            capture_output=True, text=True, check=True).stdout.strip()
    tracked_private = subprocess.run(
        ["git", "-C", str(repo_dir), "ls-files", "candidates/bmw-e92-m3"],
        capture_output=True, text=True, check=True
    ).stdout.splitlines()
    bad_tracked = [f for f in tracked_private if f.endswith((".bin", ".blend", ".glb", ".zip"))]
    changed_outside = []
    diff = subprocess.run(["git", "-C", str(repo_dir), "diff", "--name-only", "origin/main...HEAD"],
                          capture_output=True, text=True)
    if diff.returncode == 0:
        for f in diff.stdout.splitlines():
            if not f.startswith("candidates/bmw-e92-m3/"):
                changed_outside.append(f)
    return dict(
        ok=(branch == "candidate/bmw-e92-grok" and not bad_tracked and not changed_outside),
        branch=branch,
        bad_tracked_private_files=bad_tracked,
        changed_outside_e92=changed_outside,
    )

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--orig", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--report", type=Path, required=True)
    a = ap.parse_args()
    res = {
        "near": check_lod("near", a.orig, a.out),
        "far": check_lod("far", a.orig, a.out),
        "scope": check_scope(a.repo),
    }
    res["all_ok"] = res["near"]["ok"] and res["far"]["ok"] and res["scope"]["ok"]
    a.report.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "all_ok": res["all_ok"],
        "near_ok": res["near"]["ok"],
        "near_verts_tris": [res["near"]["vertices"], res["near"]["triangles"]],
        "near_deg_zero_bad": [res["near"]["degenerate_triangles"], res["near"]["zero_normals"], res["near"]["bad_indices"]],
        "near_arch_diff_mm": res["near"]["arch_outer_max_diff_mm"],
        "near_steer_x_mm": res["near"]["steering_rim_center_x_mm"],
        "near_barrel_x": res["near"]["barrel_x_bounds_mm"],
        "far_ok": res["far"]["ok"],
        "far_verts_tris": [res["far"]["vertices"], res["far"]["triangles"]],
        "far_deg_zero_bad": [res["far"]["degenerate_triangles"], res["far"]["zero_normals"], res["far"]["bad_indices"]],
        "scope_ok": res["scope"]["ok"],
    }, ensure_ascii=False, indent=2))
    if not res["all_ok"]:
        sys.exit(1)

if __name__ == "__main__":
    main()
