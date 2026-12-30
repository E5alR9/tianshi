#!/usr/bin/env python3
"""Export refined 488 Pista near & far meshes to private-handoff .blend and .glb
with independent, detachable, closed (solidified) body panels (Door_L, Door_R, Hood,
EngineDeck, FrontBumper, RearBumper, ChassisCore), plus 4 wheels and 4 fixed calipers."""
import sys, struct
from pathlib import Path
import numpy as np
import bpy, bmesh

def load_bin(path):
    sys.path.insert(0, "/workspace/tianshi/488-pista/repo/candidates/488-pista/qa/tools")
    from format_qa import parse
    M = parse(str(path))
    return dict(ax=M["ax"], pos=M["p"], nrm=M["n"], role=M["m"], grp=M["g"], idx=M["idx"].reshape(-1, 3).astype(np.int32))

ROLE_PBR = {
    1: ("Pista_BodyPaint_Role1", (0.85, 0.86, 0.84, 1.0), 0.25, 0.14),
    2: ("Pista_Glass_Role2", (0.04, 0.06, 0.09, 1.0), 0.0, 0.06),
    3: ("Pista_CarbonDark_Role3", (0.04, 0.045, 0.05, 1.0), 0.15, 0.32),
    4: ("Pista_TrimGray_Role4", (0.14, 0.15, 0.17, 1.0), 0.2, 0.45),
    5: ("Pista_UnderbodyLiner_Role5", (0.03, 0.03, 0.035, 1.0), 0.05, 0.72),
    6: ("Pista_ChromeSilver_Role6", (0.78, 0.80, 0.83, 1.0), 0.92, 0.15),
    7: ("Pista_ForgedWheel_Role7", (0.68, 0.70, 0.74, 1.0), 0.88, 0.20),
    8: ("Pista_HeadlightLED_Role8", (0.95, 0.97, 1.0, 1.0), 0.0, 0.08),
    9: ("Pista_TaillightRed_Role9", (0.82, 0.04, 0.05, 1.0), 0.0, 0.12),
    10: ("Pista_TireRubber_Role10", (0.025, 0.025, 0.028, 1.0), 0.0, 0.82),
    11: ("Pista_CCMRotor_Role11", (0.38, 0.39, 0.42, 1.0), 0.75, 0.35),
    12: ("Pista_CaliperRosso_Role12", (0.86, 0.12, 0.04, 1.0), 0.45, 0.18),
    13: ("Pista_AmberMarker_Role13", (0.92, 0.45, 0.03, 1.0), 0.0, 0.15),
    14: ("Pista_InteriorDark_Role14", (0.05, 0.055, 0.065, 1.0), 0.05, 0.65),
    28: ("Pista_LicensePlate_Role28", (0.92, 0.92, 0.92, 1.0), 0.1, 0.30),
}

def make_mat(role_id):
    name, col, met, rough = ROLE_PBR.get(int(role_id), (f"Pista_Role{int(role_id)}", (0.5, 0.5, 0.5, 1.0), 0.1, 0.5))
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF") if m.node_tree else None
    if bsdf:
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Metallic"].default_value = met
        bsdf.inputs["Roughness"].default_value = rough
        if int(role_id) in (8, 9, 13):
            bsdf.inputs["Emission Color"].default_value = col
            bsdf.inputs["Emission Strength"].default_value = 2.5
    return m

def create_mesh_obj(name, pos, idx, roles, coll, solidify_mm=0.0):
    used, inv = np.unique(idx, return_inverse=True)
    sub_p = pos[used]
    sub_f = inv.reshape(-1, 3)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(sub_p.tolist(), [], sub_f.tolist())
    # Assign per-triangle materials
    uniq_roles = sorted(set(int(r) for r in roles))
    rmap = {}
    for r in uniq_roles:
        rmap[r] = len(mesh.materials)
        mesh.materials.append(make_mat(r))
    for i, poly in enumerate(mesh.polygons):
        poly.material_index = rmap[int(roles[i])]
        poly.use_smooth = True
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    if solidify_mm > 0.0:
        mod = obj.modifiers.new("SolidifyClosedShell", "SOLIDIFY")
        mod.thickness = solidify_mm / 1000.0
        mod.offset = -1.0
        mod.use_rim = True
        mod.use_even_offset = True
        # Apply solidify so exported GLB has real closed-shell geometry
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.select_set(False)
    return obj

def classify_g0_panel(tri_centers, tri_roles):
    """Split g0 body into independent detachable panels (doors, hood, engine deck, bumpers, chassis)."""
    x, y, z = tri_centers[:, 0], tri_centers[:, 1], tri_centers[:, 2]
    ax = np.abs(x)
    labels = np.full(len(x), "ChassisCore", dtype=object)
    # Doors (L: +X, R: -X) between A-pillar and side intake
    is_door_zone = (y > -0.82) & (y < 0.62) & (z > 0.24) & (z < 0.88) & (ax > 0.72) & (tri_roles != 28)
    labels[is_door_zone & (x > 0)] = "Panel_Door_L"
    labels[is_door_zone & (x < 0)] = "Panel_Door_R"
    # Front Hood + S-Duct
    is_hood = (y > -2.18) & (y < -0.82) & (z > 0.56) & (ax < 0.68) & (tri_roles != 28)
    labels[is_hood] = "Panel_Hood"
    # Rear Engine Deck + Spoiler
    is_deck = (y > 0.68) & (y < 2.25) & (z > 0.76) & (ax < 0.72) & (tri_roles != 28)
    labels[is_deck] = "Panel_EngineDeck"
    # Front Bumper + Splitter
    is_fbumper = (y <= -1.82) & (z <= 0.62) & (tri_roles != 28)
    labels[is_fbumper] = "Panel_FrontBumper"
    # Rear Bumper + Diffuser
    is_rbumper = (y >= 1.82) & (z <= 0.76) & (tri_roles != 28)
    labels[is_rbumper] = "Panel_RearBumper"
    return labels

def populate_collection(M, prefix, coll, split_panels=False):
    I = M["idx"]
    G = M["grp"][I[:, 0]]
    R = M["role"][I[:, 0]]
    # Group 0
    g0_mask = (G == 0)
    if split_panels:
        I0, R0 = I[g0_mask], R[g0_mask]
        cen = M["pos"][I0].mean(1)
        labels = classify_g0_panel(cen, R0)
        for pname in ["Panel_Door_L", "Panel_Door_R", "Panel_Hood", "Panel_EngineDeck", "Panel_FrontBumper", "Panel_RearBumper", "ChassisCore"]:
            sel = (labels == pname)
            if not sel.any():
                continue
            solid_mm = 4.0 if pname.startswith("Panel_") else 0.0
            obj = create_mesh_obj(f"{prefix}_{pname}", M["pos"], I0[sel], R0[sel], coll, solidify_mm=solid_mm)
            # Measure open edges on detachable panels
            if solid_mm > 0.0:
                bm = bmesh.new(); bm.from_mesh(obj.data)
                open_e = sum(1 for e in bm.edges if e.is_boundary)
                bm.free()
                print(f"  {obj.name}: tris={len(obj.data.polygons)}, openEdges={open_e}")
    else:
        create_mesh_obj(f"{prefix}_Body_g0", M["pos"], I[g0_mask], R[g0_mask], coll)

    names = {
        1: "Wheel_FR_g1", 2: "Wheel_FL_g2", 3: "Wheel_RR_g3", 4: "Wheel_RL_g4",
        5: "Caliper_FR_g5", 6: "Caliper_FL_g6", 7: "Caliper_RR_g7", 8: "Caliper_RL_g8",
    }
    for g, suf in names.items():
        sel = (G == g)
        if sel.any():
            create_mesh_obj(f"{prefix}_{suf}", M["pos"], I[sel], R[sel], coll)

def main():
    args = sys.argv[sys.argv.index("--") + 1 :]
    near_bin, far_bin, out_dir = Path(args[0]), Path(args[1]), Path(args[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    c_near = bpy.data.collections.new("488Pista_Near")
    c_far = bpy.data.collections.new("488Pista_Far")
    bpy.context.scene.collection.children.link(c_near)
    bpy.context.scene.collection.children.link(c_far)

    print("Building Near collection with independent closed detachable panels...")
    populate_collection(load_bin(near_bin), "488Pista_Near", c_near, split_panels=True)
    print("Building Far collection...")
    populate_collection(load_bin(far_bin), "488Pista_Far", c_far, split_panels=False)

    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "ferrari_488_pista_v1_near.blend"))

    # Export Near GLB
    for o in bpy.data.objects: o.select_set(o.name.startswith("488Pista_Near_"))
    bpy.ops.export_scene.gltf(filepath=str(out_dir / "ferrari_488_pista_v1_near.glb"), use_selection=True, export_format="GLB")
    # Export Far GLB
    for o in bpy.data.objects: o.select_set(o.name.startswith("488Pista_Far_"))
    bpy.ops.export_scene.gltf(filepath=str(out_dir / "ferrari_488_pista_v1_far.glb"), use_selection=True, export_format="GLB")
    print("Exported .blend and .glb successfully to", out_dir)

if __name__ == "__main__":
    main()
