#!/usr/bin/env python3
"""
BRUTE GTX (slot 21) v6.1 detachable panel single-export verification & pivot/debris metadata generator.
Exports each detachable panel (BG21_Hood, BG21_Door_L, BG21_Door_R, BG21_Trunk) individually as a private GLB,
re-imports each standalone GLB to verify float32 geometry directly:
  1. Vertex envelope (all float32 vertices strictly within vehicle bbox; 0 spikes / outliers)
  2. Abnormal long edges (0 edges exceeding panel-appropriate physical threshold)
  3. Non-adjacent triangle self-intersections == 0
Also generates public pivot & debris metadata JSON (engine coords: +X=driver left, -Y=front, +Z=up).
"""
import hashlib, json, math
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

BLEND_PATH = Path("/workspace/tianshi/private-handoff/brute-gtx/v6.1/BRUTE-GTX-v6.1.blend")
PANEL_OUT_DIR = Path("/workspace/tianshi/private-handoff/brute-gtx/v6.1/panels")
META_OUT = Path("/workspace/tianshi/brute-gtx/git-wt/candidates/brute-gtx/data/v6.1_detachable_panels.json")

PANEL_OUT_DIR.mkdir(parents=True, exist_ok=True)
META_OUT.parent.mkdir(parents=True, exist_ok=True)

# Engine coordinate system: +X = driver left, -Y = front, +Z = up
DETACHABLE_SPECS = [
    {
        "name": "BG21_Hood",
        "part_id": "hood",
        "label_zh": "引擎蓋",
        "hinge_type": "rear_edge_pitch",
        "hinge_axis": [1.0, 0.0, 0.0],
        "open_angle_rad": [0.0, 0.95],
        "detach_impulse_dir": [0.0, 0.45, 0.89],
        "estimated_mass_kg": 18.5,
        "max_edge_limit_m": 0.60,
    },
    {
        "name": "BG21_Door_L",
        "part_id": "door_l",
        "label_zh": "左車門（駕駛側）",
        "hinge_type": "front_pillar_yaw",
        "hinge_axis": [0.0, 0.0, 1.0],
        "open_angle_rad": [0.0, 1.15],
        "detach_impulse_dir": [0.92, 0.25, 0.30],
        "estimated_mass_kg": 32.0,
        "max_edge_limit_m": 0.60,
    },
    {
        "name": "BG21_Door_R",
        "part_id": "door_r",
        "label_zh": "右車門（副駕側）",
        "hinge_type": "front_pillar_yaw",
        "hinge_axis": [0.0, 0.0, -1.0],
        "open_angle_rad": [0.0, 1.15],
        "detach_impulse_dir": [-0.92, 0.25, 0.30],
        "estimated_mass_kg": 32.0,
        "max_edge_limit_m": 0.60,
    },
    {
        "name": "BG21_Trunk",
        "part_id": "trunk",
        "label_zh": "後行李廂蓋",
        "hinge_type": "front_edge_pitch",
        "hinge_axis": [-1.0, 0.0, 0.0],
        "open_angle_rad": [0.0, 1.05],
        "detach_impulse_dir": [0.0, 0.60, 0.80],
        "estimated_mass_kg": 12.0,
        "max_edge_limit_m": 0.60,
    },
]

# 1. Open v6.1 .blend, compute overall vehicle bbox, and export each detachable panel standalone GLB
bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH))
all_pts = []
for o in bpy.data.objects:
    if o.type == 'MESH' and o.visible_get():
        mw = o.matrix_world
        for v in o.data.vertices:
            all_pts.append(mw @ v.co)
car_min = [min(p[i] for p in all_pts) for i in range(3)]
car_max = [max(p[i] for p in all_pts) for i in range(3)]

exported_paths = {}
for spec in DETACHABLE_SPECS:
    name = spec["name"]
    obj = bpy.data.objects[name]
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    out_glb = PANEL_OUT_DIR / f"{name}.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(out_glb),
        export_format='GLB',
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_normals=True,
        export_materials='EXPORT',
    )
    exported_paths[name] = out_glb

# 2. Re-import each standalone GLB in a clean Blender scene and verify all 3 checks on actual float32 vertices
results = []
all_passed = True
for spec in DETACHABLE_SPECS:
    name = spec["name"]
    glb_path = exported_paths[name]
    sha = hashlib.sha256(glb_path.read_bytes()).hexdigest()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    assert len(meshes) == 1, f"Expected 1 mesh in {glb_path}, got {len(meshes)}"
    obj = meshes[0]
    mw = obj.matrix_world
    me = obj.data
    me.calc_loop_triangles()

    vs = [mw @ v.co for v in me.vertices]
    ts = [tuple(t.vertices) for t in me.loop_triangles]
    pmin = [min(p[i] for p in vs) for i in range(3)]
    pmax = [max(p[i] for p in vs) for i in range(3)]
    dims = [pmax[i] - pmin[i] for i in range(3)]
    centroid = [sum(p[i] for p in vs) / len(vs) for i in range(3)]

    # Check 1: Vertex envelope (0 spikes / outliers outside vehicle bbox with 1mm tolerance)
    eps = 0.001
    out_of_box = 0
    for p in vs:
        if any(p[i] < car_min[i] - eps or p[i] > car_max[i] + eps for i in range(3)):
            out_of_box += 1

    # Check 2: Abnormal long edges
    elens = [(vs[e.vertices[0]] - vs[e.vertices[1]]).length for e in me.edges]
    elens.sort()
    max_e = elens[-1] if elens else 0.0
    med_e = elens[len(elens) // 2] if elens else 0.0
    p99_e = elens[int(0.99 * len(elens))] if elens else 0.0
    long_edges = sum(1 for l in elens if l > spec["max_edge_limit_m"])

    # Check 3: Non-adjacent triangle self-intersections (weld identical float32 positions so glTF split-normal verts count as shared)
    pos_key = {}
    vid_map = []
    for p in vs:
        k = (round(p.x, 5), round(p.y, 5), round(p.z, 5))
        if k not in pos_key:
            pos_key[k] = len(pos_key)
        vid_map.append(pos_key[k])
    wts = [(vid_map[a], vid_map[b], vid_map[c]) for a, b, c in ts]
    bvh = BVHTree.FromPolygons(vs, ts)
    ov = bvh.overlap(bvh)
    non_adj = sum(1 for i, j in ov if i < j and set(wts[i]).isdisjoint(wts[j]))

    # Compute physically realistic hinge pivot in engine coords (+X=driver left, -Y=front, +Z=up)
    if spec["part_id"] == "hood":
        # Rear edge of hood near cowl (max Y), centered in X, top Z
        pivot = [round(0.5 * (pmin[0] + pmax[0]), 4), round(pmax[1], 4), round(pmax[2] - 0.015, 4)]
    elif spec["part_id"] == "door_l":
        # Front A-pillar hinge edge (min Y), outer X, mid Z
        pivot = [round(pmax[0] - 0.025, 4), round(pmin[1], 4), round(0.5 * (pmin[2] + pmax[2]), 4)]
    elif spec["part_id"] == "door_r":
        # Front A-pillar hinge edge (min Y), outer -X, mid Z
        pivot = [round(pmin[0] + 0.025, 4), round(pmin[1], 4), round(0.5 * (pmin[2] + pmax[2]), 4)]
    else:  # trunk
        # Front edge of trunk behind rear glass (min Y), centered X, top Z
        pivot = [round(0.5 * (pmin[0] + pmax[0]), 4), round(pmin[1], 4), round(pmax[2] - 0.015, 4)]

    panel_pass = (out_of_box == 0 and long_edges == 0 and non_adj == 0)
    if not panel_pass:
        all_passed = False

    rec = {
        "name": name,
        "part_id": spec["part_id"],
        "label_zh": spec["label_zh"],
        "private_glb": f"/workspace/tianshi/private-handoff/brute-gtx/v6.1/panels/{name}.glb",
        "private_glb_sha256": sha,
        "vertex_count": len(vs),
        "triangle_count": len(ts),
        "checks": {
            "status": "PASS" if panel_pass else "FAIL",
            "out_of_envelope_vertices": out_of_box,
            "abnormal_long_edges": long_edges,
            "max_edge_limit_m": spec["max_edge_limit_m"],
            "edge_length_mm": {
                "median": round(med_e * 1000, 2),
                "p99": round(p99_e * 1000, 2),
                "max": round(max_e * 1000, 2),
            },
            "non_adjacent_self_intersections": non_adj,
        },
        "pivot": {
            "position": pivot,
            "hinge_axis": spec["hinge_axis"],
            "hinge_type": spec["hinge_type"],
            "open_angle_rad": spec["open_angle_rad"],
        },
        "debris": {
            "estimated_mass_kg": spec["estimated_mass_kg"],
            "center_of_mass": [round(x, 4) for x in centroid],
            "bbox_min": [round(x, 4) for x in pmin],
            "bbox_max": [round(x, 4) for x in pmax],
            "dimensions_m": [round(x, 4) for x in dims],
            "detach_impulse_dir": spec["detach_impulse_dir"],
            "detach_speed_range_mps": [2.5, 8.0],
            "angular_vel_range_radps": [1.5, 6.0],
        },
    }
    results.append(rec)
    print(f"[panel] {name:14s} v={len(vs):4d} t={len(ts):4d} outOfBox={out_of_box} longE={long_edges} (max={max_e*1000:.1f}mm) nonAdjSelfIsect={non_adj} -> {rec['checks']['status']}")

payload = {
    "schema_version": 1,
    "car_id": 21,
    "car_name": "BRUTE GTX",
    "milestone": "v6.1",
    "coordinate_system": "+X=driver_left, -Y=front, +Z=up (meters)",
    "vehicle_bbox": {
        "min": [round(x, 4) for x in car_min],
        "max": [round(x, 4) for x in car_max],
    },
    "overall_status": "PASS" if all_passed else "FAIL",
    "panels": results,
}
META_OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
print("Wrote", META_OUT, "overall_status=", payload["overall_status"])
