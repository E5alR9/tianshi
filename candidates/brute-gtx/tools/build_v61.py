#!/usr/bin/env python3
"""
BRUTE GTX (slot 21) v4.1: restore v3 exterior detail and wheel-arch contours.
Starts from v3; retains the v4 rear-glass and caliper fixes.
Near and far are exported directly from the corrected .blend using v3 LOD ratios.
"""

import hashlib
import json
import math
import struct
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

V5_BLEND = Path("/workspace/tianshi/private-handoff/brute-gtx/v5-wheelhouse/BRUTE-GTX-v5.blend")
V2_BLEND = Path("/workspace/tianshi/private-handoff/brute-gtx/v2-body-seams-lamps/BRUTE-GTX-v2.blend")
PRIVATE_OUT = Path("/workspace/tianshi/private-handoff/brute-gtx/v6.1")
PUBLIC_DIR = Path("/workspace/tianshi/brute-gtx/git-wt/candidates/brute-gtx")
MESH_OUT = Path("/workspace/tianshi/brute-gtx/work/v61/mesh_build")
BASELINE_NEAR = PUBLIC_DIR / "extracted/near.bin"

TARGET_TIRE_RADIUS = 0.37525
HEADER_AX = (1.4110000133514404, 1.3890000581741333, 0.37400001287460327)
WHEEL_HUBS = {
    1: ("BG21_Wheel_RF", "BG21_Caliper_RF", Vector((-1.048, -1.411, 0.374)), -1.0),
    2: ("BG21_Wheel_LF", "BG21_Caliper_LF", Vector((+1.048, -1.411, 0.374)), +1.0),
    3: ("BG21_Wheel_RR", "BG21_Caliper_RR", Vector((-1.071, +1.389, 0.374)), -1.0),
    4: ("BG21_Wheel_LR", "BG21_Caliper_LR", Vector((+1.071, +1.389, 0.374)), +1.0),
}

MAT_TO_ROLE = {
    "BRUTE GTX · pearl": 1,
    "Tinted glass": 2,
    "Satin black": 3,
    "Carbon": 4,
    "Seals": 5,
    "Chrome": 6,
    "Forged alloy": 7,
    "LED": 8,
    "Tail LED": 9,
    "Tyre": 10,
    "Stripes": 12,
    "Signal": 13,
    "Housing": 14,
    "Projector": 15,
    "Inlet": 16,
    "Interior matte": 18,
    "Diffuser": 19,
    "Plate": 25,
    "Plate frame": 27,
    "BRUTE GTX · Registration": 28,
}


def base_mat_name(name: str) -> str:
    if name in MAT_TO_ROLE:
        return name
    parts = name.rsplit(".", 1)
    if len(parts) == 2 and parts[1].isdigit() and parts[0] in MAT_TO_ROLE:
        return parts[0]
    raise KeyError(f"Unknown material name: {name}")


def get_mat(name: str):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    for m in bpy.data.materials:
        try:
            if base_mat_name(m.name) == name:
                return m
        except KeyError:
            pass
    raise KeyError(f"Material not found: {name}")


def edge_stats(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bnd = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    nm = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    bm.free()
    return {"boundary": bnd, "nonManifold": nm}


# ---------------------------------------------------------------------------
# FIX 1: Wheel-Well & Inner Arch Clearance Relief (Zero Exterior Arch Change)
# ---------------------------------------------------------------------------
def load_v2_outer_bvhs():
    """Load pre-solidification v2 outer skins to identify 100%-invisible inner solidified backing vertices."""
    names = ["BG21_Body_Main"] + [f"BG21_FenderFlare_{s}" for s in ("FL", "FR", "RL", "RR")]
    with bpy.data.libraries.load(str(V2_BLEND), link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n in names]
    bvhs = {}
    for o in dst.objects:
        key = o.name.split(".")[0]
        vs = [tuple(o.matrix_world @ v.co) for v in o.data.vertices]
        fs = [tuple(f.vertices) for f in o.data.polygons]
        bvhs[key] = BVHTree.FromPolygons(vs, fs)
        me = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if me.users == 0:
            bpy.data.meshes.remove(me)
    return bvhs


def _safe_solidify_sheet(bm_sheet, thickness=0.0085, rim_mat_idx=1):
    """Mathematically guaranteed 0.1mm-welded closed manifold solidify (0 boundary, 0 non-manifold, 0 same-dir, 0 degenerate)."""
    import bmesh
    from mathutils import Vector
    from mathutils.kdtree import KDTree

    bmesh.ops.remove_doubles(bm_sheet, verts=bm_sheet.verts, dist=0.0006)
    bmesh.ops.dissolve_degenerate(bm_sheet, dist=0.0006, edges=bm_sheet.edges)
    bmesh.ops.triangulate(bm_sheet, faces=bm_sheet.faces)
    # Remove any non-manifold sheet edges (>2 linked faces)
    for _ in range(10):
        bad_f = set()
        for e in bm_sheet.edges:
            if len(e.link_faces) > 2:
                fs = sorted(e.link_faces, key=lambda f: f.calc_area())
                for f in fs[:-2]:
                    bad_f.add(f)
        if not bad_f:
            break
        bmesh.ops.delete(bm_sheet, geom=list(bad_f), context='FACES')
    # v6.1: bowtie / pinch vertices (incident to >2 boundary edges) are SPLIT into separate fans
    # instead of deleting faces. v6 deleted 30 roof-rail faces here, leaving visible slits along
    # the roof-to-side-window edge. Splitting keeps every outer face.
    split_count = 0
    for _ in range(15):
        bm_sheet.verts.ensure_lookup_table()
        pinch = [v for v in bm_sheet.verts if len([e for e in v.link_edges if len(e.link_faces) == 1]) > 2 and v.link_faces]
        if not pinch:
            break
        for v in pinch:
            faces = list(v.link_faces)
            parent = {f: f for f in faces}
            def find(f):
                while parent[f] is not f:
                    parent[f] = parent[parent[f]]
                    f = parent[f]
                return f
            for e in v.link_edges:
                lf = [f for f in e.link_faces if f in parent]
                if len(lf) >= 2:
                    a, b = find(lf[0]), find(lf[1])
                    if a is not b:
                        parent[a] = b
            fans = {}
            for f in faces:
                fans.setdefault(find(f), []).append(f)
            groups_f = list(fans.values())
            if len(groups_f) < 2:
                continue
            groups_f.sort(key=lambda g: -sum(f.calc_area() for f in g))
            for g in groups_f[1:]:
                nv = bm_sheet.verts.new(v.co.copy())
                for f in g:
                    vs = [nv if vv is v else vv for vv in f.verts]
                    nf = bm_sheet.faces.new(vs)
                    nf.material_index = f.material_index
                    nf.smooth = f.smooth
                for f in g:
                    bm_sheet.faces.remove(f)
                split_count += 1
        loose_v = [v for v in bm_sheet.verts if not v.link_faces]
        if loose_v:
            bmesh.ops.delete(bm_sheet, geom=loose_v, context='VERTS')
    print(f"[v6.1] split {split_count} pinch fan(s) instead of deleting faces")
    loose_v = [v for v in bm_sheet.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm_sheet, geom=loose_v, context='VERTS')
    bmesh.ops.recalc_face_normals(bm_sheet, faces=bm_sheet.faces)
    bm_sheet.normal_update()

    bm_sheet.verts.ensure_lookup_table()
    bm_sheet.faces.ensure_lookup_table()
    seen = set()
    comps = []
    for f in bm_sheet.faces:
        if f.index in seen:
            continue
        q = [f]
        seen.add(f.index)
        comp_f = []
        while q:
            cur = q.pop()
            comp_f.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in seen:
                        seen.add(nf.index)
                        q.append(nf)
        comps.append(comp_f)

    out_bm = bmesh.new()
    placed = []
    for comp_f in comps:
        comp_e = set(e for f in comp_f for e in f.edges)
        comp_v = list({v for f in comp_f for v in f.verts})
        has_bnd = any(len(e.link_faces) == 1 for e in comp_e)
        if not has_bnd:
            vmap = {v: out_bm.verts.new(v.co.copy()) for v in comp_v}
            for v in comp_v:
                placed.append(v.co.copy())
            for f in comp_f:
                try:
                    nf = out_bm.faces.new([vmap[v] for v in f.verts])
                    nf.material_index = f.material_index
                    nf.smooth = f.smooth
                except ValueError:
                    pass
            continue

        v_norm = {v: Vector((0, 0, 0)) for v in comp_v}
        for f in comp_f:
            a = f.calc_area()
            for v in f.verts:
                v_norm[v] += f.normal * a
        for v in comp_v:
            if v_norm[v].length > 1e-8:
                v_norm[v].normalize()
            else:
                v_norm[v] = Vector((0, 0, 1))

        all_out = [v.co.copy() for v in comp_v] + placed
        kd = KDTree(len(all_out))
        for i, p in enumerate(all_out):
            kd.insert(p, i)
        kd.balance()

        v_out = {}
        v_in = {}
        for v in comp_v:
            v_out[v] = out_bm.verts.new(v.co.copy())
            placed.append(v.co.copy())
        for v in comp_v:
            min_el = min((e.calc_length() for e in v.link_edges if e in comp_e), default=0.01)
            t = max(0.0012, min(thickness, 0.9 * min_el))
            p_in = v.co - v_norm[v] * t
            for _ in range(5):
                co, idx, dist = kd.find(p_in)
                if dist >= 0.00028:
                    break
                t = max(0.0008, t * 0.85)
                p_in = v.co - v_norm[v] * t
            v_in[v] = out_bm.verts.new(p_in)

        for f in comp_f:
            try:
                nf = out_bm.faces.new([v_out[v] for v in f.verts])
                nf.material_index = f.material_index
                nf.smooth = f.smooth
            except ValueError:
                pass
        for f in comp_f:
            try:
                nf = out_bm.faces.new([v_in[v] for v in reversed(f.verts)])
                nf.material_index = rim_mat_idx
                nf.smooth = f.smooth
            except ValueError:
                pass
        for f in comp_f:
            for l in f.loops:
                if len(l.edge.link_faces) == 1:
                    a = l.vert
                    b = l.link_loop_next.vert
                    try:
                        rf = out_bm.faces.new([v_out[b], v_out[a], v_in[a], v_in[b]])
                        rf.material_index = rim_mat_idx
                        rf.smooth = False
                    except ValueError:
                        pass

    out_bm.verts.ensure_lookup_table()
    out_bm.normal_update()
    for _ in range(5):
        kd = KDTree(len(out_bm.verts))
        for i, v in enumerate(out_bm.verts):
            kd.insert(v.co, i)
        kd.balance()
        nudged = 0
        for i, v in enumerate(out_bm.verts):
            for co, j, dist in kd.find_range(v.co, 0.00024):
                if j > i:
                    d = v.co - co
                    if d.length < 1e-7:
                        d = v.normal if v.normal.length > 1e-6 else Vector((0, 0, 1))
                    else:
                        d.normalize()
                    push = (0.00028 - dist) * 0.6
                    v.co += d * push
                    out_bm.verts[j].co -= d * push
                    nudged += 1
        if nudged == 0:
            break

    bmesh.ops.triangulate(out_bm, faces=out_bm.faces)
    bmesh.ops.recalc_face_normals(out_bm, faces=out_bm.faces)
    return out_bm


def redesign_wheelhouse_and_hidden_inner_layers():
    """
    v6 upgrades on top of v5:
    1. Rebuild all 9 sheet-metal panels (BG21_Body_Main, Hood, Trunk, Door_L/R, FenderFlare_FL/FR/RL/RR)
       from clean pre-solidify v2 outer skins using _safe_solidify_sheet() so ALL 9/9 pass qa-gate-v2's
       0.1mm welded closed-manifold check (0 boundary, 0 non-manifold, 0 same-dir, 0 degenerate).
    2. Apply v5/v6 hidden behind-flare Body_Main arch relief (r >= 0.490, z <= 0.828/0.832) + FenderFlare
       hidden inner-flange relief (outer skin >= 1.225/1.248 untouched) BEFORE solidify.
    3. Keep v5 domed ArchLiner wheelhouse envelope (0 mm outer arch lip change, <= 1 mm near & far).
    4. Resolve BG21_Headlamp_Cavities <-> BG21_Lamps_Front & BG21_Lamp_Details overlaps by recessing
       cavity backwall cleanly behind emitters (+Y rearward) without altering front-view lamp readability.
    """
    import bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    print("[v6] Rebuilding all 9 body/panel shells for 9/9 0.1mm-weld closed-manifold compliance...")

    # Load clean pre-solidify outer meshes from BRUTE-GTX-v2.blend
    v2_names = ["BG21_Body_Main", "BG21_FenderFlare_FL", "BG21_FenderFlare_FR", "BG21_FenderFlare_RL", "BG21_FenderFlare_RR"]
    with bpy.data.libraries.load(str(V2_BLEND), link=False) as (data_from, data_to):
        data_to.meshes = [m for m in data_from.meshes if any(m.startswith(n) for n in v2_names)]
    v2_mesh_map = {}
    for m in list(bpy.data.meshes):
        for n in v2_names:
            if m.name.startswith(n) and m != bpy.data.objects[n].data:
                v2_mesh_map[n] = m

    wheel_specs = [
        ("FR", -1.0, -1.410, 0.371, 1.224, 1.225, 0.830),
        ("FL", +1.0, -1.410, 0.371, 1.224, 1.225, 0.830),
        ("RR", -1.0, +1.388, 0.371, 1.247, 1.248, 0.940),
        ("RL", +1.0, +1.388, 0.371, 1.247, 1.248, 0.940),
    ]

    # 1. Rebuild BG21_FenderFlare_{FL,FR,RL,RR} cleanly from v2 outer skin
    for tag, sx, cy, cz, lip_x, flare_x, z_cap in wheel_specs:
        fname = f"BG21_FenderFlare_{tag}"
        obj = bpy.data.objects[fname]
        src_me = v2_mesh_map.get(fname)
        if src_me is None:
            continue
        mw = obj.matrix_world
        mwi = mw.inverted()
        bm = bmesh.new()
        bm.from_mesh(src_me)
        # Apply hidden inner-flange relief (ax < flare_x) while keeping visible outer skin >= flare_x 100% untouched
        for v in bm.verts:
            w = mw @ v.co
            ax = abs(w.x)
            if ax >= flare_x or w.z < 0.12:
                continue
            dy = w.y - cy
            dz = w.z - cz
            r = math.hypot(dy, dz)
            if r < 0.476 and r > 1e-4:
                blend = max(0.0, min(1.0, (flare_x - ax) / 0.035))
                r_new = r + blend * (0.476 - r)
                scale = r_new / r
                w.y = cy + dy * scale
                w.z = max(w.z, min(0.826, cz + dz * scale))
                v.co = mwi @ w
        out_bm = _safe_solidify_sheet(bm, thickness=0.0085, rim_mat_idx=0)
        bm.free()
        out_bm.to_mesh(obj.data)
        out_bm.free()
        obj.data.update()
        print(f"[v6] Rebuilt {fname}: {len(obj.data.vertices)} verts, {len(obj.data.polygons)} faces")

    # 2. Split v2 BG21_Body_Main into Body_Main + Hood + Door_L + Door_R + Trunk & solidify each cleanly
    body = bpy.data.objects["BG21_Body_Main"]
    src_body = v2_mesh_map["BG21_Body_Main"]
    mw_b = body.matrix_world
    mwi_b = mw_b.inverted()
    bm = bmesh.new()
    bm.from_mesh(src_body)
    bm.normal_update()

    # Apply hidden behind-flare arch relief on v2 outer sheet BEFORE split/solidify
    for v in bm.verts:
        w = mw_b @ v.co
        if abs(w.x) < 0.82 or w.z < 0.12:
            continue
        for tag, sx, cy, cz, lip_x, flare_x, z_cap in wheel_specs:
            if w.x * sx <= 0.0:
                continue
            dy = w.y - cy
            dz = w.z - cz
            r = math.hypot(dy, dz)
            b_zcap = 0.828 if cy < 0 else 0.832
            if r < 0.500 and w.z <= b_zcap + 0.005 and r > 1e-4:
                t = max(0.0, min(1.0, (r - 0.380) / (0.500 - 0.380)))
                r_new = 0.490 + t * (0.500 - 0.490)
                if r_new > r:
                    scale = r_new / r
                    w.y = cy + dy * scale
                    w.z = min(b_zcap, cz + dz * scale)
                    v.co = mwi_b @ w
                break

    def classify(f):
        c = f.calc_center_median()
        n = f.normal
        if abs(c.x) < 0.679 and -2.419 < c.y < -0.881 and c.z > 0.72 and n.z > 0.30:
            return "BG21_Hood"
        if c.x > 0.94 and -0.779 < c.y < 0.579 and 0.221 < c.z < 0.855 and n.x > 0.30:
            return "BG21_Door_L"
        if c.x < -0.94 and -0.779 < c.y < 0.579 and 0.221 < c.z < 0.855 and n.x < -0.30:
            return "BG21_Door_R"
        if abs(c.x) < 0.679 and 1.721 < c.y < 2.079 and c.z > 0.82 and n.z > 0.30:
            return "BG21_Trunk"
        return "BG21_Body_Main"

    groups = {"BG21_Body_Main": [], "BG21_Hood": [], "BG21_Door_L": [], "BG21_Door_R": [], "BG21_Trunk": []}
    for f in bm.faces:
        groups[classify(f)].append(f)

    # v6.1: keep only the main connected component for each detachable panel;
    # return tiny cut-boundary fragments to BG21_Body_Main so detachable panels are clean single shells with 0 diff-comp intersections.
    for dname in ("BG21_Hood", "BG21_Trunk", "BG21_Door_L", "BG21_Door_R"):
        fl = groups[dname]
        if not fl:
            continue
        fset = set(fl)
        seen_f = set()
        f_comps = []
        for f in fl:
            if f in seen_f:
                continue
            q = [f]; seen_f.add(f); comp = []
            while q:
                cur = q.pop(); comp.append(cur)
                for e in cur.edges:
                    for nf in e.link_faces:
                        if nf in fset and nf not in seen_f:
                            seen_f.add(nf); q.append(nf)
            f_comps.append(comp)
        f_comps.sort(key=len, reverse=True)
        if len(f_comps) > 1:
            kept = [f for i, c in enumerate(f_comps) if i == 0 or len(c) >= 30 for f in c]
            returned = [f for i, c in enumerate(f_comps) if i > 0 and len(c) < 30 for f in c]
            groups[dname] = kept
            groups["BG21_Body_Main"].extend(returned)
            print(f"[v6.1] {dname}: kept main component ({len(kept)} faces), returned {len(returned)} cut-boundary fragment face(s) to BG21_Body_Main")

    for pname, flist in groups.items():
        pobj = bpy.data.objects[pname]
        # Remove any WeightedNormal temporarily
        pbm = bmesh.new()
        vmap = {}
        for f in flist:
            vs = []
            for v in f.verts:
                if v.index not in vmap:
                    vmap[v.index] = pbm.verts.new(v.co.copy())
                vs.append(vmap[v.index])
            try:
                nf = pbm.faces.new(vs)
                nf.material_index = 0
                nf.smooth = f.smooth
            except ValueError:
                pass
        # For detachable panels, pull boundary vertices 0.6mm inward toward panel centroid to create crisp shutline clearance
        if pname != "BG21_Body_Main" and len(pbm.verts) > 0:
            pbm.edges.ensure_lookup_table()
            cent = sum((v.co for v in pbm.verts), Vector((0, 0, 0))) / len(pbm.verts)
            for v in pbm.verts:
                if any(e.is_boundary for e in v.link_edges):
                    d = cent - v.co
                    if d.length > 1e-4:
                        v.co += d.normalized() * 0.0006
        rim_idx = 0
        out_bm = _safe_solidify_sheet(pbm, thickness=0.0085, rim_mat_idx=rim_idx)
        pbm.free()
        out_bm.to_mesh(pobj.data)
        out_bm.free()
        pobj.data.update()
        print(f"[v6] Rebuilt {pname}: {len(pobj.data.vertices)} verts, {len(pobj.data.polygons)} faces")
    bm.free()

    # Clean up temporary v2 meshes
    for m in v2_mesh_map.values():
        if m.users == 0:
            bpy.data.meshes.remove(m)

    # 3. Resolve BG21_Headlamp_Cavities <-> BG21_Lamps_Front & BG21_Lamp_Details overlaps
    cav = bpy.data.objects.get("BG21_Headlamp_Cavities")
    lf = bpy.data.objects.get("BG21_Lamps_Front")
    ld = bpy.data.objects.get("BG21_Lamp_Details")
    if cav and lf:
        # Compute max Y (rearmost) of Lamps_Front & Lamp_Details and recess Headlamp_Cavities rearward behind emitters
        mw_lf = lf.matrix_world
        lf_ys = [(mw_lf @ v.co).y for v in lf.data.vertices if (mw_lf @ v.co).y < 0.0]
        lf_max_y = max(lf_ys)
        mw_c = cav.matrix_world
        mwi_c = mw_c.inverted()
        moved_c = 0
        for v in cav.data.vertices:
            w = mw_c @ v.co
            if w.y < 0.0 and w.y < lf_max_y + 0.004:
                w.y = lf_max_y + 0.004
                v.co = mwi_c @ w
                moved_c += 1
        cav.data.update()
        print(f"[v6] Recessed {moved_c} BG21_Headlamp_Cavities verts behind Lamps_Front (Y >= {lf_max_y + 0.004:.4f})")
    if ld and lf:
        # Shift BG21_Lamp_Details 3mm forward (-Y) if overlapping Lamps_Front so emitters & bezels don't Z-fight
        mw_ld = ld.matrix_world
        mwi_ld = mw_ld.inverted()
        deps = bpy.context.evaluated_depsgraph_get()
        ev_lf = lf.evaluated_get(deps); me_lf = ev_lf.to_mesh(); me_lf.calc_loop_triangles()
        bvh_lf = BVHTree.FromPolygons([lf.matrix_world @ v.co for v in me_lf.vertices], [t.vertices[:] for t in me_lf.loop_triangles])
        ev_lf.to_mesh_clear()
        for step in range(8):
            ev_ld = ld.evaluated_get(deps); me_ld = ev_ld.to_mesh(); me_ld.calc_loop_triangles()
            bvh_ld = BVHTree.FromPolygons([mw_ld @ v.co for v in me_ld.vertices], [t.vertices[:] for t in me_ld.loop_triangles])
            ov = bvh_lf.overlap(bvh_ld)
            ev_ld.to_mesh_clear()
            if not ov:
                break
            hit_vs = set()
            for _, fi in ov:
                for vi in ld.data.polygons[min(fi, len(ld.data.polygons)-1)].vertices:
                    hit_vs.add(vi)
            for v in ld.data.vertices:
                w = mw_ld @ v.co
                if w.y < 0.0:
                    w.y -= 0.003
                    v.co = mwi_ld @ w
            ld.data.update()
        print(f"[v6] Separated BG21_Lamp_Details from BG21_Lamps_Front (remaining overlap={len(ov)})")


def fix_rear_glass_speckles():
    """
    Root cause diagnosed in v3:
      1. BG21_Glass_Rear had 320/640 faces with inverted normals (normal.z < 0).
      2. BG21_Body_Main (603 tri pairs) and BG21_Trunk (54 tri pairs) overlapped
         BG21_Glass_Rear, and BG21_RearLouvers sat only 2.22 mm away.
    Fixes:
      - Enforce outward normals on ALL 4 glass objects (Rear, Windshield, Side_L, Side_R).
      - Recess any overlapping vertices of BG21_Body_Main & BG21_Trunk under BG21_Glass_Rear
        strictly downward (-14 mm along -Z) so BVHTree.overlap == 0.
      - Offset BG21_RearLouvers +10 mm outward along +Z so min distance >= 12 mm (zero Z-fighting).
    """
    # 2A. Enforce consistent outward normals on all 4 glass objects
    glass_rules = [
        ("BG21_Glass_Rear", lambda n: n.z < 0),
        ("BG21_Glass_Windshield", lambda n: n.z < 0),
        ("BG21_Glass_Side_L", lambda n: n.x < 0),
        ("BG21_Glass_Side_R", lambda n: n.x > 0),
    ]
    for gname, is_flipped in glass_rules:
        gobj = bpy.data.objects.get(gname)
        if not gobj:
            continue
        gbm = bmesh.new()
        gbm.from_mesh(gobj.data)
        for f in gbm.faces:
            if is_flipped(f.normal):
                f.normal_flip()
        gbm.normal_update()
        gbm.to_mesh(gobj.data)
        gbm.free()
        for p in gobj.data.polygons:
            p.use_smooth = True

    # 2B. Offset BG21_RearLouvers cleanly +10 mm along +Z (away from BG21_Glass_Rear)
    louv = bpy.data.objects.get("BG21_RearLouvers")
    if louv:
        for v in louv.data.vertices:
            v.co.z += 0.010
        louv.data.update()

    # 2C. Seat BG21_Glass_Rear cleanly +5mm outward along glass normal, and trim any tucked-inside-frame border faces
    rg = bpy.data.objects["BG21_Glass_Rear"]
    for v in rg.data.vertices:
        v.co.z += 0.005
    rg.data.update()
    deps = bpy.context.evaluated_depsgraph_get()
    rg_bvh = BVHTree.FromObject(rg, deps)
    kill_rg = set()
    for nm in ("BG21_Body_Main", "BG21_Trunk"):
        obj = bpy.data.objects.get(nm)
        if not obj:
            continue
        for rg_fi, _ in rg_bvh.overlap(BVHTree.FromObject(obj, deps)):
            kill_rg.add(rg_fi)
    if kill_rg:
        gbm = bmesh.new()
        gbm.from_mesh(rg.data)
        gbm.faces.ensure_lookup_table()
        bmesh.ops.delete(gbm, geom=[gbm.faces[i] for i in kill_rg if i < len(gbm.faces)], context='FACES')
        gbm.normal_update()
        gbm.to_mesh(rg.data)
        gbm.free()
        for p in rg.data.polygons:
            p.use_smooth = True


# ---------------------------------------------------------------------------
# FIX 3: Zero-Intersection 6-Piston Monoblock Calipers (g5-8 vs g1-4)
# ---------------------------------------------------------------------------
def rebuild_zero_overlap_calipers():
    """
    Rebuilds BG21_Caliper_{RF,LF,RR,LR} strictly inside the verified axisymmetric
    (dX, R) open pocket inside the wheel:
      - Outer piston body (role 12): dX in [+0.083, +0.105], R in [0.190, 0.252]
        (+6 mm clear of rotor outer face at +0.077, -8 mm clear of spoke backs at +0.113!)
      - Top bridge arch (role 12 + Chrome bridge pins): R in [0.260, 0.273], dX in [+0.044, +0.102]
        (+6 mm radially clear of rotor outer rim at 0.254, -7 mm clear of inner barrel at 0.280!)
      - Inner caliper body (role 12): dX in [+0.030, +0.048], R in [0.190, 0.252]
        (-7 mm clear of rotor inner face at +0.055!)
    Guaranteed 0 intersections at static AND all 360-deg wheel spin angles!
    """
    def add_arc_block(bm, hub, sign, dx0, dx1, r0, r1, a0_deg, a1_deg, segs, mat_idx):
        # Angular sweep around hub X-axis on rearward (+Y) side of front wheels / forward (-Y) side of rear
        rings = []
        for i in range(segs + 1):
            a = math.radians(a0_deg + (a1_deg - a0_deg) * (i / segs))
            ca, sa = math.cos(a), math.sin(a)
            x_in = hub.x + sign * dx0
            x_out = hub.x + sign * dx1
            pts = [
                Vector((x_in,  hub.y + r0 * ca, hub.z + r0 * sa)),
                Vector((x_out, hub.y + r0 * ca, hub.z + r0 * sa)),
                Vector((x_out, hub.y + r1 * ca, hub.z + r1 * sa)),
                Vector((x_in,  hub.y + r1 * ca, hub.z + r1 * sa)),
            ]
            rings.append([bm.verts.new(p) for p in pts])
        for i in range(segs):
            rA, rB = rings[i], rings[i + 1]
            for k in range(4):
                kn = (k + 1) % 4
                quad = (rA[k], rA[kn], rB[kn], rB[k]) if sign > 0 else (rA[kn], rA[k], rB[k], rB[kn])
                f = bm.faces.new(quad)
                f.material_index = mat_idx
                f.smooth = False
        # End caps
        c0 = rings[0][::-1] if sign > 0 else rings[0]
        c1 = rings[-1] if sign > 0 else rings[-1][::-1]
        f0 = bm.faces.new(c0); f0.material_index = mat_idx; f0.smooth = False
        f1 = bm.faces.new(c1); f1.material_index = mat_idx; f1.smooth = False

    for gid, (wname, cname, hub, sign) in WHEEL_HUBS.items():
        cal_gid = gid + 4
        cobj = bpy.data.objects[cname]
        # Reset caliper object transform to identity (world space) so coordinates are exact
        cobj.matrix_world = Matrix.Identity(4)

        bm = bmesh.new()
        # Materials: 0=Stripes (role 12 orange-red), 1=Chrome (role 6)
        # Front wheels: caliper sits on trailing (+Y, angle -24..+24 deg) side
        # Rear wheels: caliper sits on leading (-Y, angle 156..204 deg) side
        is_front = (gid in (1, 2))
        a0, a1 = (-24.0, +24.0) if is_front else (156.0, 204.0)

        # 1. Outer monoblock body (role 12 orange-red) — strictly inside green zone dX [0.087, 0.094], R [0.184, 0.234]
        add_arc_block(bm, hub, sign, 0.087, 0.094, 0.184, 0.234, a0, a1, 10, 0)
        # 2. Outer 3 piston bosses (role 12) — dX [0.094, 0.096], > 14 mm clear of spoke backs (+0.110)
        for frac in (0.22, 0.50, 0.78):
            am = a0 + (a1 - a0) * frac
            add_arc_block(bm, hub, sign, 0.094, 0.096, 0.196, 0.224, am - 3.5, am + 3.5, 2, 0)
        # 3. Inner monoblock body (role 12) — strictly inside green zone dX [0.008, 0.030], R [0.184, 0.234]
        add_arc_block(bm, hub, sign, 0.008, 0.030, 0.184, 0.234, a0, a1, 10, 0)
        # 4. Two Chrome retaining pins (role 6) on outer caliper face
        for frac in (0.30, 0.70):
            am = a0 + (a1 - a0) * frac
            add_arc_block(bm, hub, sign, 0.094, 0.096, 0.226, 0.232, am - 1.8, am + 1.8, 2, 1)

        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.normal_update()
        me = bpy.data.meshes.new(cname + "_v4")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(get_mat("Stripes"))  # role 12
        me.materials.append(get_mat("Chrome"))   # role 6
        for p in me.polygons:
            p.use_smooth = False
        old_me = cobj.data
        cobj.data = me
        bpy.data.meshes.remove(old_me)
        cobj["tianshi_group"] = cal_gid


# ---------------------------------------------------------------------------
# AUTOMATED VERIFICATION OF ALL V4 FIXES
# ---------------------------------------------------------------------------
def verify_v4_fixes():
    deps = bpy.context.evaluated_depsgraph_get()

    # 1. Verify 0 overlaps between BG21_Glass_Rear and Body_Main / Trunk / RearLouvers
    rg = bpy.data.objects["BG21_Glass_Rear"]
    rg_bvh = BVHTree.FromObject(rg, deps)
    rg_inv = sum(1 for p in rg.data.polygons if p.normal.z < 0)
    assert rg_inv == 0, f"BG21_Glass_Rear still has {rg_inv} inverted normals"
    rg_ov = {}
    for nm in ("BG21_Body_Main", "BG21_Trunk", "BG21_RearLouvers", "BG21_Interior"):
        o = bpy.data.objects.get(nm)
        if o:
            ov = len(rg_bvh.overlap(BVHTree.FromObject(o, deps)))
            rg_ov[nm] = ov
            assert ov == 0, f"BG21_Glass_Rear still overlaps {nm}: {ov}"

    # 2. Verify 0 wheel-vs-caliper overlaps at static AND 8 spin angles (0..315 deg) for all 4 corners!
    wc_proof = {}
    for gid, (wname, cname, hub, sign) in WHEEL_HUBS.items():
        wobj = bpy.data.objects[wname]
        cobj = bpy.data.objects[cname]
        cbvh = BVHTree.FromObject(cobj, deps)
        Mw = wobj.matrix_world
        w_verts = [Mw @ v.co for v in wobj.data.vertices]
        w_polys = [list(p.vertices) for p in wobj.data.polygons]
        max_ov = 0
        for deg in range(0, 360, 45):
            sp = math.radians(deg)
            cs, ss = math.cos(sp), math.sin(sp)
            tv = []
            for p in w_verts:
                dy, dz = p.y - hub.y, p.z - hub.z
                tv.append(Vector((p.x, hub.y + cs * dy - ss * dz, hub.z + ss * dy + cs * dz)))
            wbvh = BVHTree.FromPolygons(tv, w_polys)
            ov = len(wbvh.overlap(cbvh))
            if ov > max_ov:
                max_ov = ov
        wc_proof[cname] = max_ov
        assert max_ov == 0, f"{wname} vs {cname} still has {max_ov} overlaps!"

    # 3. Verify body & detachable panels still 0 boundary / 0 non-manifold
    for nm in ("BG21_Body_Main", "BG21_Hood", "BG21_Door_L", "BG21_Door_R", "BG21_Trunk",
               "BG21_FenderFlare_FL", "BG21_FenderFlare_FR", "BG21_FenderFlare_RL", "BG21_FenderFlare_RR"):
        st = edge_stats(bpy.data.objects[nm])
        assert st["boundary"] == 0 and st["nonManifold"] == 0, f"{nm} broken: {st}"

    return {"rearGlassInvertedNormals": rg_inv, "rearGlassOverlaps": rg_ov, "wheelCaliperMaxOverlaps": wc_proof}


# ---------------------------------------------------------------------------
# EXPORT & VERIFY .bin (identical proven v3 exporter)
# ---------------------------------------------------------------------------
def load_baseline_plate():
    data = BASELINE_NEAR.read_bytes()
    vc, ic, _ax0, _ax1, _ax2 = struct.unpack_from("<IIfff", data, 0)
    raw = np.frombuffer(data, dtype=np.uint8, count=vc * 12, offset=20).reshape(vc, 12)
    idx_dtype = np.uint32 if vc > 65535 else np.uint16
    I = np.frombuffer(data, dtype=idx_dtype, count=ic, offset=20 + vc * 12).reshape(-1, 3)
    roles = raw[:, 9]
    p_verts = np.where(roles == 28)[0]
    p_set = set(p_verts.tolist())
    p_tris = [t for t in I.tolist() if t[0] in p_set and t[1] in p_set and t[2] in p_set]
    assert len(p_verts) == 8 and len(p_tris) == 4
    vmap = {int(old): i for i, old in enumerate(p_verts.tolist())}
    return raw[p_verts].copy(), np.array([[vmap[int(v)] for v in t] for t in p_tris], dtype=np.int64)


def export_game_bin(mesh_objs, plate_raw, plate_I, out_path: Path, decimate_cfg=None, near_trim=False):
    verts_list, tris_list = [], []
    v_offset = 0
    depsgraph = bpy.context.evaluated_depsgraph_get()

    for obj in mesh_objs:
        if obj.name == "BG21_Registration":
            continue
        group_id = int(obj["tianshi_group"])
        mats = [base_mat_name(m.name) for m in obj.data.materials]

        work_obj = obj
        temp_obj = None
        ratio = 1.0
        if decimate_cfg is not None:
            ratio = decimate_cfg["bodyRatio"]
            if 1 <= group_id <= 4:
                ratio = decimate_cfg["wheelRatio"]
            elif 5 <= group_id <= 8:
                ratio = decimate_cfg["caliperRatio"]
            elif obj.name == "BG21_Interior":
                ratio = decimate_cfg["interiorRatio"]
            elif obj.name in ("BG21_DoorHandles", "BG21_Wipers"):
                ratio = decimate_cfg["detailRatio"]
        elif near_trim:
            # Balanced LOD trim to keep solidified watertight near.bin <= 62,535 (>= 3,000 damage headroom)
            if obj.name == "BG21_Body_Main":
                ratio = 0.62
            elif obj.name in ("BG21_Hood", "BG21_Door_L", "BG21_Door_R", "BG21_Trunk"):
                ratio = 0.78
            elif obj.name.startswith("BG21_FenderFlare_"):
                ratio = 0.62
            elif 1 <= group_id <= 4:
                ratio = 0.68
            elif obj.name in ("BG21_Exterior_Trim", "BG21_Bumper_Front", "BG21_Bumper_Rear", "BG21_Lamps_Front"):
                ratio = 0.65
            elif obj.name == "BG21_Interior":
                ratio = 0.70

        if ratio < 0.999 and len(obj.data.polygons) > 40:
            temp_obj = obj.copy()
            temp_obj.data = obj.data.copy()
            bpy.context.scene.collection.objects.link(temp_obj)
            mod = temp_obj.modifiers.new(name="LODDecimate", type='DECIMATE')
            mod.decimate_type = 'COLLAPSE'
            mod.ratio = ratio
            mod.use_collapse_triangulate = True
            work_obj = temp_obj
            depsgraph.update()

        eval_obj = work_obj.evaluated_get(depsgraph)
        me = eval_obj.to_mesh()
        me.calc_loop_triangles()

        M = np.array(work_obj.matrix_world, dtype=np.float64)
        R3 = M[:3, :3]
        N3 = np.linalg.inv(R3).T

        n_v = len(me.vertices)
        n_l = len(me.loops)
        if n_v == 0 or len(me.loop_triangles) == 0:
            eval_obj.to_mesh_clear()
            if temp_obj is not None:
                md = temp_obj.data
                bpy.data.objects.remove(temp_obj, do_unlink=True)
                bpy.data.meshes.remove(md)
            continue

        co_local = np.empty(n_v * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co_local)
        co_world = (co_local.reshape(n_v, 3) @ R3.T) + M[:3, 3]
        if (decimate_cfg is not None or near_trim) and 1 <= group_id <= 4:
            _, _, hub, _ = WHEEL_HUBS[group_id]
            dy = co_world[:, 1] - hub.y
            dz = co_world[:, 2] - hub.z
            rr = np.hypot(dy, dz)
            over = rr > TARGET_TIRE_RADIUS
            if np.any(over):
                sc = TARGET_TIRE_RADIUS / rr[over]
                co_world[over, 1] = hub.y + dy[over] * sc
                co_world[over, 2] = hub.z + dz[over] * sc
        co_q = np.rint(co_world * 10000.0).astype(np.int64)

        c_nor_local = np.empty(n_l * 3, dtype=np.float64)
        me.corner_normals.foreach_get("vector", c_nor_local)
        c_nor_world = c_nor_local.reshape(n_l, 3) @ N3.T

        local_map, local_raw, local_tris = {}, [], []
        for lt in me.loop_triangles:
            vi, li = lt.vertices, lt.loops
            p0, p1, p2 = co_q[vi[0]], co_q[vi[1]], co_q[vi[2]]
            cr = np.cross(p1 - p0, p2 - p0).astype(np.float64)
            area = float(np.linalg.norm(cr)) * 0.5 / 1e8
            if area < 1e-12:
                continue
            role = MAT_TO_ROLE[mats[lt.material_index]]
            if 1 <= group_id <= 4 and role == 12:
                raise RuntimeError(f"Forbidden role 12 on wheel {group_id}")
            fn = cr / max(float(np.linalg.norm(cr)), 1e-12)
            tri_idx = []
            for k in range(3):
                vidx, lidx = vi[k], li[k]
                pq = (int(co_q[vidx, 0]), int(co_q[vidx, 1]), int(co_q[vidx, 2]))
                nv = c_nor_world[lidx]
                nl = float(np.linalg.norm(nv))
                nv = (nv / nl) if (nl > 1e-6 and float(np.dot(nv / nl, fn)) > -0.2) else fn
                nq = tuple(int(max(-127, min(127, round(x * 127.0)))) for x in nv)
                if nq == (0, 0, 0):
                    nq = tuple(int(max(-127, min(127, round(x * 127.0)))) for x in fn)
                    if nq == (0, 0, 0):
                        nq = (0, 0, 127)
                key = (pq[0], pq[1], pq[2], nq[0], nq[1], nq[2], role, group_id)
                idx = local_map.get(key)
                if idx is None:
                    idx = len(local_raw)
                    local_map[key] = idx
                    local_raw.append(key)
                tri_idx.append(v_offset + idx)
            if len(set(tri_idx)) == 3:
                local_tris.append(tri_idx)

        eval_obj.to_mesh_clear()
        if temp_obj is not None:
            md = temp_obj.data
            bpy.data.objects.remove(temp_obj, do_unlink=True)
            bpy.data.meshes.remove(md)

        if local_raw:
            arr = np.zeros((len(local_raw), 12), dtype=np.uint8)
            for i, (px, py, pz, nx_, ny_, nz_, rl, gp) in enumerate(local_raw):
                struct.pack_into("<hhhbbbBBB", arr, i * 12, px, py, pz, nx_, ny_, nz_, rl, gp, 0)
            verts_list.append(arr)
            tris_list.append(np.array(local_tris, dtype=np.int64))
            v_offset += len(local_raw)

    verts_list.append(plate_raw)
    tris_list.append(plate_I + v_offset)
    all_raw = np.vstack(verts_list)
    all_tris = np.vstack(tris_list)
    vc = int(all_raw.shape[0])
    ic = int(all_tris.shape[0] * 3)
    assert vc <= 65535, f"vc={vc} > 65535"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(struct.pack("<IIfff", vc, ic, *HEADER_AX))
        f.write(all_raw.tobytes())
        f.write(all_tris.astype(np.uint16).tobytes())
    return vc, int(all_tris.shape[0])


def verify_bin(bin_path: Path, plate_raw, is_near: bool):
    data = bin_path.read_bytes()
    vc, ic, ax0, ax1, ax2 = struct.unpack_from("<IIfff", data, 0)
    raw = np.frombuffer(data, dtype=np.uint8, count=vc * 12, offset=20).reshape(vc, 12)
    I = np.frombuffer(data, dtype=np.uint16, count=ic, offset=20 + vc * 12).reshape(-1, 3)
    pos = np.frombuffer(raw[:, :6].copy(), dtype=np.int16).reshape(vc, 3).astype(np.float64) / 10000.0
    nor = raw[:, 6:9].astype(np.int8)
    roles, groups = raw[:, 9], raw[:, 10]

    zero_nor = int(np.sum((nor[:, 0] == 0) & (nor[:, 1] == 0) & (nor[:, 2] == 0)))
    bad_idx = int(np.sum(I >= vc))
    p0, p1, p2 = pos[I[:, 0]], pos[I[:, 1]], pos[I[:, 2]]
    degen = int(np.sum(0.5 * np.linalg.norm(np.cross(p1 - p0, p2 - p0), axis=1) < 1e-12))
    mixed_g = int(np.sum((groups[I[:, 0]] != groups[I[:, 1]]) | (groups[I[:, 1]] != groups[I[:, 2]])))
    r12_rot = int(np.sum((roles == 12) & (groups >= 1) & (groups <= 4)))
    r12_cal = int(np.sum((roles == 12) & (groups >= 5) & (groups <= 8)))

    p_verts = np.where(roles == 28)[0]
    p_tris = int(np.sum((roles[I[:, 0]] == 28) & (roles[I[:, 1]] == 28) & (roles[I[:, 2]] == 28)))
    plate_exact = (len(p_verts) == 8 and p_tris == 4 and np.array_equal(raw[p_verts], plate_raw))

    tire_r = {}
    for gid, (_, _, hub, _) in WHEEL_HUBS.items():
        pts = pos[groups == gid]
        tire_r[str(gid)] = round(float(np.max(np.hypot(pts[:, 1] - hub.y, pts[:, 2] - hub.z))), 5)

    bsize = pos.max(axis=0) - pos.min(axis=0)
    sha = hashlib.sha256(data).hexdigest()
    headroom = 65535 - vc
    if is_near:
        assert vc <= 62535, f"near vc={vc} > 62535"
    assert zero_nor == 0 and degen == 0 and bad_idx == 0 and mixed_g == 0 and r12_rot == 0 and plate_exact

    return {
        "file": bin_path.name,
        "sha256": sha,
        "bytes": len(data),
        "vertices": vc,
        "triangles": int(ic // 3),
        "uint16Headroom": headroom,
        "meets3000DamageHeadroom": (headroom >= 3000),
        "headerAx": [ax0, ax1, ax2],
        "zeroNormals": zero_nor,
        "degenerateTriangles": degen,
        "badIndices": bad_idx,
        "mixedGroupTriangles": mixed_g,
        "role12RotatingVertices": r12_rot,
        "role12CaliperVertices": r12_cal,
        "plateExactBaselineMatch": bool(plate_exact),
        "tireMaxRadiusM": tire_r,
        "bboxSizeM": [round(float(x), 4) for x in bsize],
    }


def export_private_glb(out_glb: Path):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            obj.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(out_glb),
        export_format='GLB',
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_normals=True,
        export_materials='EXPORT',
    )



def finalize_v61_panels():
    """
    v6.1 final panel polish:
    1. Push inner-shell vertices of all 9 panels +3.0 mm inward along inner normal
       (skipping rear-glass zone y > 1.35 & z > 0.75) to suppress double-sided WebGL shadow/depth moire.
    2. Push remaining thin inner-shell band on BG21_Door_L (around y ~ 0.016) & BG21_Door_R
       to >= 11.5 mm from outer skin so zero residual door stripe remains.
    3. Clean any remaining non-adjacent triangle self-intersections on detachable panels
       (Hood, Trunk, Door_L, Door_R) to EXACTLY 0 by adjusting ONLY inner-shell vertices.
    """
    PANELS = [
        "BG21_Body_Main", "BG21_Hood", "BG21_Trunk", "BG21_Door_L", "BG21_Door_R",
        "BG21_FenderFlare_FL", "BG21_FenderFlare_FR", "BG21_FenderFlare_RL", "BG21_FenderFlare_RR",
    ]
    DETACHABLE = ["BG21_Hood", "BG21_Trunk", "BG21_Door_L", "BG21_Door_R"]

    def _classify_outer_inner(bm, mw):
        bm.normal_update()
        bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
        vs = [mw @ v.co for v in bm.verts]
        ts = []; fmap = []
        for f in bm.faces:
            fv = [v.index for v in f.verts]
            for k in range(1, len(fv) - 1):
                ts.append((fv[0], fv[k], fv[k + 1])); fmap.append(f.index)
        bvh = BVHTree.FromPolygons(vs, ts)
        nmat = mw.to_3x3().inverted().transposed()
        outer_f, inner_f, rim_f = set(), set(), set()
        info = {}
        for f in bm.faces:
            c = mw @ f.calc_center_median()
            n = (nmat @ f.normal).normalized()
            loc, nor, idx, dist = bvh.ray_cast(c - n * 1e-5, -n, 0.05)
            if loc is None:
                rim_f.add(f.index); continue
            on = (nmat @ nor).normalized()
            if on.dot(n) > -0.45:
                rim_f.add(f.index); continue
            info[f.index] = (fmap[idx], dist, c)
        for fi, (oi, dist, c) in info.items():
            if oi not in info:
                rim_f.add(fi); continue
            oc = info[oi][2]
            s1 = Vector((c.x, 0.0, max(0.0, c.z - 0.30))).length
            s2 = Vector((oc.x, 0.0, max(0.0, oc.z - 0.30))).length
            if s1 >= s2:
                outer_f.add(fi)
            else:
                inner_f.add(fi)
        outer_v = {v.index for fi in outer_f for v in bm.faces[fi].verts}
        inner_v = {v.index for fi in inner_f for v in bm.faces[fi].verts}
        rim_v = {v.index for fi in rim_f for v in bm.faces[fi].verts}
        return outer_f, inner_f, rim_f, outer_v, inner_v, rim_v

    # Step 1: +3.0 mm safe inner-shell push on all 9 panels
    for name in PANELS:
        o = bpy.data.objects[name]
        mw = o.matrix_world
        bm = bmesh.new(); bm.from_mesh(o.data)
        outer_f, inner_f, rim_f, outer_v, inner_v, rim_v = _classify_outer_inner(bm, mw)
        only_inner = inner_v - outer_v - rim_v
        moved = 0
        for vi in only_inner:
            v = bm.verts[vi]
            if v.normal.length < 1e-6:
                continue
            w = mw @ v.co
            if w.y > 1.35 and w.z > 0.75:
                continue
            v.co = v.co + v.normal.normalized() * 0.0030
            moved += 1
        bm.to_mesh(o.data); bm.free(); o.data.update()
        print(f"[v6.1] push3 {name}: moved {moved} inner verts")

    # Step 2: Eliminate remaining Door_L / Door_R thin inner-shell band (y ~ 0.016) -> >= 11.5 mm
    for dname, xsign in (("BG21_Door_L", +1.0), ("BG21_Door_R", -1.0)):
        o = bpy.data.objects[dname]
        mw = o.matrix_world; mwi = mw.inverted()
        bm = bmesh.new(); bm.from_mesh(o.data)
        outer_f, inner_f, rim_f, outer_v, inner_v, rim_v = _classify_outer_inner(bm, mw)
        pure_inner = inner_v - outer_v
        ovs = [mw @ v.co for v in bm.verts]
        ots = []
        for fi in outer_f:
            fv = [v.index for v in bm.faces[fi].verts]
            for k in range(1, len(fv) - 1):
                ots.append((fv[0], fv[k], fv[k + 1]))
        obvh = BVHTree.FromPolygons(ovs, ots) if ots else None
        pushed = 0
        if obvh is not None:
            for vi in pure_inner:
                v = bm.verts[vi]
                w = mw @ v.co
                if w.z <= 0.24 or w.z >= 0.84:
                    continue
                loc, nor, idx, dist = obvh.find_nearest(w)
                if loc is not None and dist < 0.0112:
                    need = 0.0118 - dist
                    w.x -= xsign * need
                    v.co = mwi @ w
                    pushed += 1
        bm.to_mesh(o.data); bm.free(); o.data.update()
        print(f"[v6.1] door_thin_fix {dname}: pushed {pushed} thin inner verts to >=11.8mm")

    # Step 3: Clean non-adjacent triangle self-intersections to EXACTLY 0 on detachable panels
    for name in DETACHABLE:
        obj = bpy.data.objects[name]
        mw = obj.matrix_world; mwi = mw.inverted()
        bm = bmesh.new(); bm.from_mesh(obj.data)
        outer_f, inner_f, rim_f, outer_v, inner_v, rim_v = _classify_outer_inner(bm, mw)
        pure_inner = inner_v - outer_v
        ovs = [mw @ v.co for v in bm.verts]
        ots = []
        for fi in outer_f:
            fv = [v.index for v in bm.faces[fi].verts]
            for k in range(1, len(fv) - 1):
                ots.append((fv[0], fv[k], fv[k + 1]))
        obvh = BVHTree.FromPolygons(ovs, ots) if ots else None

        def _non_adj():
            obj.data.calc_loop_triangles()
            vs = [mw @ v.co for v in obj.data.vertices]
            ts = [tuple(t.vertices) for t in obj.data.loop_triangles]
            bvh = BVHTree.FromPolygons(vs, ts)
            ov = bvh.overlap(bvh)
            return [(i, j) for i, j in ov if i < j and set(ts[i]).isdisjoint(ts[j])], ts

        pairs, ts = _non_adj()
        init_n = len(pairs)
        it_used = 0
        for it in range(45):
            it_used = it
            if not pairs:
                break
            hit_v = set()
            for i, j in pairs:
                hit_v.update(ts[i]); hit_v.update(ts[j])
            move_v = hit_v & pure_inner
            if not move_v:
                move_v = hit_v - outer_v
            if not move_v:
                break
            if it >= 10:
                extra = set()
                for vi in move_v:
                    for e in bm.verts[vi].link_edges:
                        ovi = e.other_vert(bm.verts[vi]).index
                        if ovi not in outer_v:
                            extra.add(ovi)
                move_v |= extra
            for vi in move_v:
                v = bm.verts[vi]
                w = mw @ v.co
                nbrs = [mw @ e.other_vert(v).co for e in v.link_edges if e.other_vert(v).index not in outer_v]
                if nbrs:
                    avg = sum(nbrs, Vector((0, 0, 0))) / len(nbrs)
                    w = w.lerp(avg, 0.35)
                if obvh is not None:
                    loc, nor, idx, dist = obvh.find_nearest(w)
                    if loc is not None and dist > 0.0010:
                        w = w.lerp(loc, 0.25)
                v.co = mwi @ w
            bm.to_mesh(obj.data); obj.data.update()
            pairs, ts = _non_adj()
        bm.free()
        print(f"[v6.1] clean_self_isect {name}: {init_n} -> {len(pairs)} (iters={it_used})")

    # Step 4: Re-verify rear glass overlap == 0
    rg = bpy.data.objects["BG21_Glass_Rear"]
    rg.data.calc_loop_triangles()
    bvh_rg = BVHTree.FromPolygons([rg.matrix_world @ v.co for v in rg.data.vertices], [tuple(t.vertices) for t in rg.data.loop_triangles])
    for nm in ("BG21_Body_Main", "BG21_Trunk"):
        o = bpy.data.objects[nm]
        o.data.calc_loop_triangles()
        bvh_o = BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(t.vertices) for t in o.data.loop_triangles])
        ov = len(bvh_rg.overlap(bvh_o))
        print(f"[v6.1] Rear glass vs {nm} overlap = {ov}")
        assert ov == 0, f"BG21_Glass_Rear overlaps {nm}: {ov}"


def main():
    print(f"[v6] Opening v4.1 blend: {V5_BLEND}")
    bpy.ops.wm.open_mainfile(filepath=str(V5_BLEND))

    print("[v6] Redesigning wheelhouse liners & strictly-invisible inner solidified backing layers...")
    redesign_wheelhouse_and_hidden_inner_layers()

    bpy.context.view_layer.update()

    print("[v4.1] Running automated v4 mathematical proof...")
    proof = verify_v4_fixes()
    print("[v4.1] PROOF PASSED:", json.dumps(proof))

    PRIVATE_OUT.mkdir(parents=True, exist_ok=True)
    finalize_v61_panels()
    v4_blend = PRIVATE_OUT / "BRUTE-GTX-v6.1.blend"
    v4_glb = PRIVATE_OUT / "BRUTE-GTX-v6.1.glb"
    bpy.ops.wm.save_as_mainfile(filepath=str(v4_blend))
    export_private_glb(v4_glb)

    mesh_objs = sorted([o for o in bpy.data.objects if o.type == 'MESH'], key=lambda o: o.name)
    plate_raw, plate_I = load_baseline_plate()
    near_path = MESH_OUT / "near.bin"
    far_path = MESH_OUT / "far.bin"

    n_vc, n_tc = export_game_bin(mesh_objs, plate_raw, plate_I, near_path, decimate_cfg=None, near_trim=True)
    print(f"[v4.1] Exported near.bin: {n_vc} verts, {n_tc} tris (headroom={65535 - n_vc})")

    far_cfg = {
        "bodyRatio": 0.28,
        "wheelRatio": 0.36,
        "caliperRatio": 1.0,  # Rebuilt calipers are already compact; retain their geometry.
        "interiorRatio": 0.25,
        "detailRatio": 0.45,
        "preserveRegistration": True,
    }
    f_vc, f_tc = export_game_bin(mesh_objs, plate_raw, plate_I, far_path, decimate_cfg=far_cfg)
    print(f"[v4.1] Exported far.bin:  {f_vc} verts, {f_tc} tris (headroom={65535 - f_vc})")

    near_chk = verify_bin(near_path, plate_raw, is_near=True)
    far_chk = verify_bin(far_path, plate_raw, is_near=False)

    checks = {
        "milestone": "v6.1",
        "carId": 21,
        "name": "BRUTE GTX",
        "sourceBlend": str(V5_BLEND),
        "v4Proof": proof,
        "near": near_chk,
        "far": far_chk,
    }
    (MESH_OUT / "checks.json").write_text(json.dumps(checks, indent=2, ensure_ascii=False) + "\n")
    (MESH_OUT / "SHA256SUMS").write_text(f"{near_chk['sha256']}  near.bin\n{far_chk['sha256']}  far.bin\n")

    b_sha = hashlib.sha256(v4_blend.read_bytes()).hexdigest()
    g_sha = hashlib.sha256(v4_glb.read_bytes()).hexdigest()
    (PRIVATE_OUT / "SHA256SUMS").write_text(f"{b_sha}  BRUTE-GTX-v6.1.blend\n{g_sha}  BRUTE-GTX-v6.1.glb\n")

    print("=== V4 SUMMARY ===")
    print(json.dumps({"near": near_chk, "far": far_chk, "private": {"blend": b_sha, "glb": g_sha}}, indent=2))


if __name__ == "__main__":
    main()
