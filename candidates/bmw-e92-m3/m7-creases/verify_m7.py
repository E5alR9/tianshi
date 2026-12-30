#!/usr/bin/env python3
"""Quick opens/exports/format & exact-dimension sanity check for BMW E92 M3 Milestone 7."""
import json, struct, sys
from pathlib import Path

def check_bin(path: Path, comp_path: Path):
    data = path.read_bytes()
    nv, ni, fy, ry, fr = struct.unpack_from("<IIfff", data, 0)
    expected_size = 20 + nv * 12 + ni * 2
    assert len(data) == expected_size, f"{path.name}: size {len(data)} != {expected_size}"
    assert nv <= 65535, f"{path.name}: nv {nv} exceeds uint16"
    assert abs(fy - (-1.3805)) < 1e-4 and abs(ry - 1.3805) < 1e-4, f"wheelbase header drift: {fy}, {ry}"
    assert abs(fr - 0.3266) < 1e-4, f"header FRONT_R changed: {fr} != 0.3266"

    xs, ys, zs = [], [], []
    role12, plate_v, zero_n = 0, 0, 0
    groups, roles = set(), set()
    body_xs, body_ys, body_zs = [], [], []
    chin_zs = []
    comps = json.loads(comp_path.read_text(encoding="utf-8"))
    mirror_ranges = [(c["firstVertex"], c["firstVertex"] + c["vertexCount"]) for c in comps if "mirror" in c["name"].lower()]
    chin_ranges = [(c["firstVertex"], c["firstVertex"] + c["vertexCount"]) for c in comps if "chin" in c["name"].lower() or "front bumper" in c["name"].lower()]

    def in_ranges(idx, ranges):
        return any(a <= idx < b for a, b in ranges)

    for i in range(nv):
        x, y, z, nx, ny, nz, role, grp, _ = struct.unpack_from("<hhhbbbBBB", data, 20 + i * 12)
        fx, fy_v, fz = x / 10000.0, y / 10000.0, z / 10000.0
        xs.append(fx); ys.append(fy_v); zs.append(fz)
        roles.add(role); groups.add(grp)
        if role == 12: role12 += 1
        if role == 28: plate_v += 1
        if (nx, ny, nz) == (0, 0, 0): zero_n += 1
        if not in_ranges(i, mirror_ranges):
            body_xs.append(fx); body_ys.append(fy_v); body_zs.append(fz)
        if in_ranges(i, chin_ranges):
            chin_zs.append(fz)

    plate_tris = sum(c["indexCount"] // 3 for c in comps if c["role"] == 28)
    assert role12 == 0, f"{path.name}: unexpected role 12 verts={role12}"
    assert plate_v == 8 and plate_tris == 4, f"{path.name}: plate verts/tris={plate_v}/{plate_tris}"
    assert groups.issubset(set(range(9))), f"{path.name}: invalid groups {groups}"
    assert zero_n == 0, f"{path.name}: zero normals={zero_n}"

    indices = struct.unpack_from("<" + "H" * ni, data, 20 + nv * 12)
    deg = 0
    for k in range(0, ni, 3):
        a, b, c = indices[k], indices[k+1], indices[k+2]
        if a == b or b == c or a == c:
            deg += 1; continue
        ax, ay, az = struct.unpack_from("<hhh", data, 20 + a * 12)
        bx, by, bz = struct.unpack_from("<hhh", data, 20 + b * 12)
        cx, cy, cz = struct.unpack_from("<hhh", data, 20 + c * 12)
        ux, uy, uz = bx - ax, by - ay, bz - az
        vx, vy, vz = cx - ax, cy - ay, cz - az
        if (uy*vz - uz*vy, uz*vx - ux*vz, ux*vy - uy*vx) == (0, 0, 0):
            deg += 1
    assert deg == 0, f"{path.name}: degenerate tris={deg}"

    by_min, by_max = min(body_ys), max(body_ys)
    bx_min, bx_max = min(body_xs), max(body_xs)
    bz_min, bz_max = min(body_zs), max(body_zs)
    return {
        "file": path.name, "verts": nv, "tris": ni // 3, "objects": len(comps),
        "header_fy": round(fy, 4), "header_ry": round(ry, 4), "header_fr": round(fr, 4),
        "wheelbase_mm": round((ry - fy) * 1000, 1),
        "length_mm": round((by_max - by_min) * 1000, 1),
        "front_overhang_mm": round((fy - by_min) * 1000, 1),
        "rear_overhang_mm": round((by_max - ry) * 1000, 1),
        "width_no_mirrors_mm": round((bx_max - bx_min) * 1000, 1),
        "width_with_mirrors_mm": round((max(xs) - min(xs)) * 1000, 1),
        "height_mm": round((bz_max - bz_min) * 1000, 1),
        "chin_min_z_mm": round(min(chin_zs) * 1000, 1),
        "plate_verts_tris": f"{plate_v}/{plate_tris}",
        "role12_verts": role12, "zero_normals": zero_n, "degenerate_tris": deg,
        "groups": sorted(groups),
    }

def main():
    d = Path(sys.argv[1])
    out = [check_bin(d / f"{lod}.bin", d / f"{lod}-components.json") for lod in ("near", "far")]
    print(json.dumps(out, indent=2))

if __name__ == "__main__":
    main()
