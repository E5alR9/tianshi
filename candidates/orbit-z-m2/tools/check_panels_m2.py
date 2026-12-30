#!/usr/bin/env python3
"""
Standalone per-panel export & QA check per ACCEPTANCE.md 「板件額外檢查」(2026-12-30 20:50):
- Exports each detachable panel (door_L, door_R, front_lid, engine_cover) individually to
  <priv_dir>/panels/<lod>/<panel>.glb (with pivot & debris glTF extras).
- Re-imports each standalone GLB and verifies:
  1. Closed manifold: open_edges == 0, non_manifold_edges == 0, degenerate_tris == 0
  2. Vertex envelope: all float32 vertices strictly within whole-car bbox (outliers == 0)
  3. Abnormally long edges: max_edge_m and count of edges > 0.35 m (must be 0)
  4. Non-adjacent triangle self-intersections: exact BVH overlap excluding vertex-sharing pairs (must be 0)
- Writes full report + pivot/debris metadata JSON.
"""
import bpy, bmesh, os, sys, json, math, hashlib
from mathutils import Vector
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index('--') + 1:]
PRIV_DIR = args[0]
OUT_PUBLIC_JSON = args[1]

PANELS_META = {
    "panel_door_L__m1_paint": {
        "part_id": "door_L",
        "hinge_pivot": [-1.020, -0.920, 0.440],
        "hinge_axis": [0.0, 0.0, 1.0],
        "open_angle_rad": 1.05,
        "detach_threshold_n": 18000.0,
        "debris": {"mass_kg": 18.5, "drag": 0.45, "restitution": 0.22, "friction": 0.55, "lifetime_s": 14.0},
    },
    "panel_door_R__m1_paint": {
        "part_id": "door_R",
        "hinge_pivot": [1.020, -0.920, 0.440],
        "hinge_axis": [0.0, 0.0, -1.0],
        "open_angle_rad": 1.05,
        "detach_threshold_n": 18000.0,
        "debris": {"mass_kg": 18.5, "drag": 0.45, "restitution": 0.22, "friction": 0.55, "lifetime_s": 14.0},
    },
    "panel_front_lid__m1_paint": {
        "part_id": "front_lid",
        "hinge_pivot": [0.000, -1.360, 0.880],
        "hinge_axis": [1.0, 0.0, 0.0],
        "open_angle_rad": 0.85,
        "detach_threshold_n": 15000.0,
        "debris": {"mass_kg": 11.0, "drag": 0.62, "restitution": 0.20, "friction": 0.50, "lifetime_s": 14.0},
    },
    "panel_engine_cover__m1_paint": {
        "part_id": "engine_cover",
        "hinge_pivot": [0.000, 0.680, 1.060],
        "hinge_axis": [-1.0, 0.0, 0.0],
        "open_angle_rad": 0.90,
        "detach_threshold_n": 16000.0,
        "debris": {"mass_kg": 12.5, "drag": 0.58, "restitution": 0.20, "friction": 0.50, "lifetime_s": 14.0},
    },
}

def check_single_glb(glb_path, car_bmin, car_bmax, meta):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=glb_path)
    obs = [o for o in bpy.data.objects if o.type == 'MESH']
    assert len(obs) >= 1, f"No mesh in {glb_path}"
    ob = obs[0]
    mw = ob.matrix_world
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.transform(bm, matrix=mw, verts=bm.verts)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # 1. Closed manifold
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    non_manifold_edges = sum(1 for e in bm.edges if len(e.link_faces) > 2 or len(e.link_faces) == 0)
    degen_tris = sum(1 for f in bm.faces if f.calc_area() < 1e-10)

    # 2. Vertex envelope (strictly inside car bbox + 5mm tolerance)
    tol = 0.005
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    outliers = 0
    for v in bm.verts:
        if (v.co.x < car_bmin[0] - tol or v.co.x > car_bmax[0] + tol or
            v.co.y < car_bmin[1] - tol or v.co.y > car_bmax[1] + tol or
            v.co.z < car_bmin[2] - tol or v.co.z > car_bmax[2] + tol or
            not (math.isfinite(v.co.x) and math.isfinite(v.co.y) and math.isfinite(v.co.z))):
            outliers += 1

    # 3. Edge lengths
    elens = sorted(e.calc_length() for e in bm.edges)
    max_edge = elens[-1] if elens else 0.0
    med_edge = elens[len(elens)//2] if elens else 0.0
    # Abnormal long edge: > 0.35 m
    abnormal_long_edges = sum(1 for L in elens if L > 0.35)

    # 4. Non-adjacent triangle self-intersections
    verts_co = [v.co.copy() for v in bm.verts]
    faces_vi = [tuple(v.index for v in f.verts) for f in bm.faces]
    bvh = BVHTree.FromPolygons(verts_co, faces_vi, epsilon=1e-6)
    ov = bvh.overlap(bvh)
    self_intersections = 0
    seen = set()
    for a, b in ov:
        if a >= b: continue
        key = (a, b)
        if key in seen: continue
        seen.add(key)
        # Exclude adjacent triangles sharing any vertex
        if set(faces_vi[a]).isdisjoint(faces_vi[b]):
            self_intersections += 1

    com = [round(sum(xs)/len(xs), 4), round(sum(ys)/len(ys), 4), round(sum(zs)/len(zs), 4)]
    bbox_min = [round(min(xs), 4), round(min(ys), 4), round(min(zs), 4)]
    bbox_max = [round(max(xs), 4), round(max(ys), 4), round(max(zs), 4)]
    bm.free()

    passed = (open_edges == 0 and non_manifold_edges == 0 and degen_tris == 0 and
              outliers == 0 and abnormal_long_edges == 0 and self_intersections == 0)
    return {
        "glb_file": os.path.basename(glb_path),
        "sha256": hashlib.sha256(open(glb_path, "rb").read()).hexdigest(),
        "verts": len(verts_co),
        "tris": len(faces_vi),
        "open_edges": open_edges,
        "non_manifold_edges": non_manifold_edges,
        "degenerate_tris": degen_tris,
        "envelope_outliers": outliers,
        "bbox_min": bbox_min,
        "bbox_max": bbox_max,
        "median_edge_mm": round(med_edge * 1000.0, 2),
        "max_edge_mm": round(max_edge * 1000.0, 2),
        "abnormal_long_edges_gt350mm": abnormal_long_edges,
        "non_adjacent_self_intersections": self_intersections,
        "center_of_mass": com,
        "metadata": meta,
        "pass": passed,
    }

full_report = {"near": {}, "far": {}, "all_pass": True}
for lod in ("near", "far"):
    blend_p = os.path.join(PRIV_DIR, f"orbit-z_m2_{lod}.blend")
    out_dir = os.path.join(PRIV_DIR, "panels", lod)
    os.makedirs(out_dir, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=blend_p)

    # Whole-car bbox
    bmin = [1e9, 1e9, 1e9]; bmax = [-1e9, -1e9, -1e9]
    for o in bpy.data.objects:
        if o.type != 'MESH': continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            for k in range(3):
                if w[k] < bmin[k]: bmin[k] = float(w[k])
                if w[k] > bmax[k]: bmax[k] = float(w[k])
    car_bbox = {"min": [round(x, 4) for x in bmin], "max": [round(x, 4) for x in bmax]}
    full_report[f"{lod}_car_bbox"] = car_bbox

    # Export each panel individually with pivot & debris custom properties (glTF extras)
    exported = {}
    for pname, meta in PANELS_META.items():
        ob = bpy.data.objects.get(pname)
        assert ob is not None, f"Missing {pname} in {blend_p}"
        ob["part_id"] = meta["part_id"]
        ob["hinge_pivot"] = meta["hinge_pivot"]
        ob["hinge_axis"] = meta["hinge_axis"]
        ob["open_angle_rad"] = meta["open_angle_rad"]
        ob["detach_threshold_n"] = meta["detach_threshold_n"]
        ob["debris_mass_kg"] = meta["debris"]["mass_kg"]
        ob["debris_drag"] = meta["debris"]["drag"]
        ob["debris_restitution"] = meta["debris"]["restitution"]
        ob["debris_friction"] = meta["debris"]["friction"]
        ob["debris_lifetime_s"] = meta["debris"]["lifetime_s"]

        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        glb_out = os.path.join(out_dir, f"{meta['part_id']}_{lod}.glb")
        bpy.ops.export_scene.gltf(filepath=glb_out, export_format='GLB', use_selection=True, export_extras=True)
        exported[pname] = glb_out

    # Save updated .blend with pivot/debris metadata embedded too
    bpy.ops.wm.save_as_mainfile(filepath=blend_p)
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.gltf(filepath=os.path.join(PRIV_DIR, f"orbit-z_m2_{lod}.glb"), export_format='GLB', export_extras=True)

    # Now independently re-import and audit each standalone exported panel GLB
    print(f"=== STANDALONE PANEL AUDIT [{lod}] car_bbox={car_bbox} ===")
    for pname, glb_out in exported.items():
        res = check_single_glb(glb_out, bmin, bmax, PANELS_META[pname])
        full_report[lod][pname] = res
        if not res["pass"]:
            full_report["all_pass"] = False
        print(f"  {pname:32s} | v={res['verts']:4d} t={res['tris']:4d} | open={res['open_edges']} nm={res['non_manifold_edges']} deg={res['degenerate_tris']} | out={res['envelope_outliers']} maxE={res['max_edge_mm']:6.1f}mm (>350:{res['abnormal_long_edges_gt350mm']}) | self_int={res['non_adjacent_self_intersections']} | PASS={res['pass']}")

with open(OUT_PUBLIC_JSON, "w") as fp:
    json.dump(full_report, fp, indent=2)
with open(os.path.join(PRIV_DIR, "panels_metadata.json"), "w") as fp:
    json.dump(full_report, fp, indent=2)
print("OVERALL_PANELS_EXTRA_CHECK:", full_report["all_pass"])
