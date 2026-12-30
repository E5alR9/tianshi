"""Build BMW i8 Coupe (2014) v2 clean geometry, PBR GLBs and parts.json for near/mid/far.

Usage:
  blender -b --disable-autoexec --factory-startup -t 4 --python-exit-code 1 \
    --python build_v2.py -- <editable_glb> <out_dir>
"""
import bpy, bmesh, json, math, sys, hashlib
from pathlib import Path
from mathutils import Vector, Matrix
import numpy as np

args = sys.argv[sys.argv.index('--') + 1:]
SRC_GLB = Path(args[0]).resolve()
OUT = Path(args[1]).resolve()
OUT.mkdir(parents=True, exist_ok=True)

# Engine coordinates: +X driver left, -Y forward, +Z up.
# Source GLB imported into Blender has front = -X, driver left = -Y, +Z up.
# Rigid +90 deg rotation around Z: (x, y, z) -> (-y, x, z), det = +1.
ROT_Z90 = Matrix.Rotation(math.pi / 2.0, 4, 'Z')

# Material name -> engine role (per ACCEPTANCE.md: role 12 reserved for orange-red calipers in fixed groups 5-8; dark materials use role 3).
ROLE_MAP = {
    'Ionic silver white': 1,
    'Dark laminated glass': 2,
    'Satin exposed carbon': 3,
    'Painted panel gap': 3,
    'Cockpit charcoal upholstery': 3,
    'Cockpit seat inserts': 3,
    'Machined metal': 7,
    'Cool white LED': 8,
    'Brake & rear light': 9,
    'Tyre rubber': 10,
    'Ceramic brake': 11,
    'Caliper orange': 12,
    'Electric blue accent': 15,
    'Recessed intake': 16,
}

# Wheel group mapping matching coach.vert and M2 v4:
# g1=FR(-X,-Y), g2=FL(+X,-Y), g3=RR(-X,+Y), g4=RL(+X,+Y)
# Calipers: g5=FR, g6=FL, g7=RR, g8=RL
WHEEL_GROUP = {'FR': 1, 'FL': 2, 'RR': 3, 'RL': 4}
CALIPER_GROUP = {'FR': 5, 'FL': 6, 'RR': 7, 'RL': 8}

# Official 2014 EU BMW i8 wheel specs (engine coords: X lateral, Y longitudinal, Z up)
WHEELS = [
    # (name, x_sign, hy, wheel_r, tyrew, track, disc_r)
    ('FL', +1, -1.400, 0.35150, 0.195, 1.644, 0.170),
    ('FR', -1, -1.400, 0.35150, 0.195, 1.644, 0.170),
    ('RL', +1, +1.400, 0.35075, 0.215, 1.721, 0.165),
    ('RR', -1, +1.400, 0.35075, 0.215, 1.721, 0.165),
]
INCHR = 0.254

LOD_CFG = {
    'near': dict(tire_seg=48, disc_seg=36, hub_seg=24, lug_seg=10, cal_seg=8, body_decimate=None, drop_far_detail=False),
    'mid':  dict(tire_seg=32, disc_seg=24, hub_seg=16, lug_seg=8,  cal_seg=6, body_decimate=0.48, drop_far_detail=False),
    'far':  dict(tire_seg=24, disc_seg=18, hub_seg=12, lug_seg=6,  cal_seg=4, body_decimate=0.24, drop_far_detail=True),
}

def clean_mesh_object(ob, area_eps=1e-9, weld_eps=5e-5):
    """Triangulate, weld near-coincident verts, remove degenerate tris and loose verts."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    if weld_eps > 0:
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=weld_eps)
    bad_faces = [f for f in bm.faces if len(f.verts) < 3 or f.calc_area() < area_eps]
    if bad_faces:
        bmesh.ops.delete(bm, geom=bad_faces, context='FACES')
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.normal_update()
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

def make_mesh_obj(name, verts, faces, mat, smooth=True, parent=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(mat)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    if parent is not None:
        ob.parent = parent
    clean_mesh_object(ob, area_eps=1e-9, weld_eps=0.0)
    return ob

def lathe_x(name, profile, radial, mat, parent):
    """Lathe around local X axis (engine wheel spin axis).
    profile: list of (x, r) pairs. Handles r=0 endpoints as clean triangle fans (0 degenerate tris).
    """
    verts = []
    rings = []
    for x, r in profile:
        if r <= 1e-7:
            idx = len(verts)
            verts.append((x, 0.0, 0.0))
            rings.append([idx])
        else:
            start = len(verts)
            for i in range(radial):
                th = i * 2.0 * math.pi / radial
                verts.append((x, r * math.cos(th), r * math.sin(th)))
            rings.append(list(range(start, start + radial)))
    faces = []
    for a, b in zip(rings[:-1], rings[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        elif len(a) == 1:
            c = a[0]
            for i in range(radial):
                faces.append((c, b[i], b[(i + 1) % radial]))
        elif len(b) == 1:
            c = b[0]
            for i in range(radial):
                faces.append((a[i], c, a[(i + 1) % radial]))
        else:
            for i in range(radial):
                ni = (i + 1) % radial
                faces.append((a[i], a[ni], b[ni], b[i]))
    return make_mesh_obj(name, verts, faces, mat, True, parent)

def build_u_caliper(name, side, x_disc_in, x_disc_out, x_spoke_in, disc_r, segs, mat, parent):
    """Watertight U-shaped fixed brake caliper straddling the brake disc with guaranteed clearance.
    Local engine coords: +X outward when side=+1, -X outward when side=-1.
    Guarantees >=3 mm clearance to disc, >=4 mm to spokes, >=42 mm to rim inner barrel.
    """
    # Cross-section in (outward_x, r) plane (8-vertex U-polygon, CCW):
    xi0 = x_disc_in - 0.018   # inner face of inner jaw
    xi1 = x_disc_in - 0.003   # 3 mm inboard of disc
    xo0 = x_disc_out + 0.003  # 3 mm outboard of disc
    xo1 = x_spoke_in - 0.004  # 4 mm inboard of spokes
    r0  = disc_r - 0.044      # inner radial extent of jaws
    r1  = disc_r + 0.004      # 4 mm radial clearance above disc outer edge
    r2  = disc_r + 0.024      # outer radial extent (<= 0.194 m << 0.236 m rim barrel)

    prof = [
        (xi0, r0), (xi1, r0), (xi1, r1), (xo0, r1),
        (xo0, r0), (xo1, r0), (xo1, r2), (xi0, r2),
    ]
    # Angular span behind hub (+Y, +Z quadrant, matching original caliper visual position)
    th0 = math.radians(12.0)
    th1 = math.radians(44.0)
    np_ = len(prof)
    verts = []
    for k in range(segs + 1):
        th = th0 + (th1 - th0) * k / segs
        ct, st = math.cos(th), math.sin(th)
        for ox, rr in prof:
            verts.append((side * ox, rr * ct, rr * st))
    faces = []
    for k in range(segs):
        a = k * np_
        b = (k + 1) * np_
        for j in range(np_):
            nj = (j + 1) % np_
            if side > 0:
                faces.append((a + j, a + nj, b + nj, b + j))
            else:
                faces.append((a + j, b + j, b + nj, a + nj))
    # End caps (triangulated U-polygon: 3 quads = 6 tris per cap)
    # Quads of U: (0,1,2,7), (2,3,6,7), (3,4,5,6)
    cap_quads = [(0, 1, 2, 7), (2, 3, 6, 7), (3, 4, 5, 6)]
    for q in cap_quads:
        if side > 0:
            faces.append((q[0], q[3], q[2], q[1]))
            off = segs * np_
            faces.append((off + q[0], off + q[1], off + q[2], off + q[3]))
        else:
            faces.append((q[0], q[1], q[2], q[3]))
            off = segs * np_
            faces.append((off + q[0], off + q[3], off + q[2], off + q[1]))
    ob = make_mesh_obj(name, verts, faces, mat, False, parent)
    # Recompute consistent outward normals
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return ob

def build_wheel_assembly(wname, side, hy, wheel_r, tyrew, track, disc_r, cfg, mats):
    steer = bpy.data.objects.new('SUSP_' + wname, None)
    bpy.context.collection.objects.link(steer)
    steer.location = (side * track / 2.0, hy, wheel_r)

    root = bpy.data.objects.new('WHEEL_' + wname, None)
    bpy.context.collection.objects.link(root)
    root.parent = steer
    root.location = (0.0, 0.0, 0.0)

    w = tyrew / 2.0
    out = side * (w - 0.018)
    # Tire (exact radius = wheel_r, ground min = 0.0000 m in all LODs)
    tire_prof = [
        (-w + 0.018, INCHR), (-w + 0.004, wheel_r - 0.035),
        (-w + 0.019, wheel_r - 0.008), (-w + 0.042, wheel_r),
        ( w - 0.042, wheel_r), ( w - 0.019, wheel_r - 0.008),
        ( w - 0.004, wheel_r - 0.035), ( w - 0.018, INCHR),
        (-w + 0.018, INCHR),
    ]
    lathe_x('K_Tire_' + wname, tire_prof, cfg['tire_seg'], mats['Tyre rubber'], root)

    # Rim barrel (exact inner radius = 0.236 m, outer = 0.249 m)
    rim_prof = [
        (out - side * 0.050, INCHR - 0.018),
        (out,                INCHR - 0.018),
        (out,                INCHR - 0.005),
        (out - side * 0.045, INCHR - 0.005),
        (out - side * 0.050, INCHR - 0.018),
    ]
    lathe_x('L_Rim_' + wname, rim_prof, cfg['tire_seg'], mats['Machined metal'], root)

    # Brake disc (exact same axial position as original: out - side*0.048 to out - side*0.060)
    disc_prof = [
        (out - side * 0.048, 0.052),
        (out - side * 0.048, disc_r),
        (out - side * 0.060, disc_r),
        (out - side * 0.060, 0.052),
        (out - side * 0.048, 0.052),
    ]
    lathe_x('M_Disc_' + wname, disc_prof, cfg['disc_seg'], mats['Ceramic brake'], root)

    # Hub (clean closed caps at r=0 -> 0 degenerate tris)
    hub_prof = [
        (out - side * 0.035, 0.0),
        (out - side * 0.035, 0.067),
        (out,                0.067),
        (out,                0.0),
    ]
    lathe_x('M_Hub_' + wname, hub_prof, cfg['hub_seg'], mats['Machined metal'], root)

    # 5 split Y-spokes (exact same geometry as original, rotated to engine local coords)
    sp_verts = []
    sp_faces = []
    for i in range(5):
        theta = i * 2.0 * math.pi / 5.0
        for offset in (-0.095, 0.095):
            a = theta + offset
            b = theta + 0.01
            ring = [
                (out - side * 0.016, 0.066 * math.cos(b - 0.074), 0.066 * math.sin(b - 0.074)),
                (out - side * 0.016, 0.071 * math.cos(b + 0.074), 0.071 * math.sin(b + 0.074)),
                (out,                (INCHR - 0.018) * math.cos(a + 0.062), (INCHR - 0.018) * math.sin(a + 0.062)),
                (out,                (INCHR - 0.018) * math.cos(a - 0.062), (INCHR - 0.018) * math.sin(a - 0.062)),
            ]
            back = [(x - side * 0.014, y, z) for x, y, z in ring]
            off_v = len(sp_verts)
            sp_verts.extend(ring + back)
            for q in [(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]:
                sp_faces.append(tuple(off_v + idx for idx in q))
    sp_ob = make_mesh_obj('L_Spoke_' + wname, sp_verts, sp_faces, mats['Machined metal'], True, root)
    bm = bmesh.new(); bm.from_mesh(sp_ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(sp_ob.data); bm.free(); sp_ob.data.update()

    # 5 lug bolts (clean caps at r=0 -> 0 degenerate tris)
    for i in range(5):
        a = i * 2.0 * math.pi / 5.0
        lug_prof = [
            (out + side * 0.002, 0.0),
            (out + side * 0.002, 0.009),
            (out + side * 0.009, 0.009),
            (out + side * 0.009, 0.0),
        ]
        lug = lathe_x(f'L_Lug_{wname}_{i}', lug_prof, cfg['lug_seg'], mats['Machined metal'], root)
        lug.location = (0.0, 0.044 * math.cos(a), 0.044 * math.sin(a))

    # U-shaped fixed caliper on SUSP_<wname>
    # Outward-positive distances from hub:
    out_abs = w - 0.018
    x_disc_in  = out_abs - 0.060
    x_disc_out = out_abs - 0.048
    x_spoke_in = out_abs - 0.030  # spoke back face at hub = (out - 0.016) - 0.014 = out - 0.030
    build_u_caliper('M_Caliper_' + wname, side, x_disc_in, x_disc_out, x_spoke_in,
                    disc_r, cfg['cal_seg'], mats['Caliper orange'], steer)

def extract_parts(lod_name):
    """Export current Blender scene to parts.json (engine coords, groups 0..8, roles, + role 28 plates)."""
    bpy.context.view_layer.update()
    parts = []
    for ob in sorted(bpy.context.scene.objects, key=lambda o: o.name):
        if ob.type != 'MESH' or len(ob.data.polygons) == 0:
            continue
        # Determine group from parent hierarchy
        grp = 0
        p = ob.parent
        chain = []
        while p is not None:
            chain.append(p.name)
            p = p.parent
        wheel_tag = next((c[6:] for c in chain if c.startswith('WHEEL_')), None)
        susp_tag  = next((c[5:] for c in chain if c.startswith('SUSP_')), None)
        if wheel_tag is not None:
            grp = WHEEL_GROUP[wheel_tag]
        elif susp_tag is not None:
            grp = CALIPER_GROUP[susp_tag]

        mw = ob.matrix_world
        ob.data.calc_loop_triangles()
        # Split by material slot (H_CABIN has 2 materials)
        by_mat = {}
        for tri in ob.data.loop_triangles:
            by_mat.setdefault(tri.material_index, []).append(tuple(tri.vertices))
        for mi, tris in sorted(by_mat.items()):
            mat_name = ob.data.materials[mi].name if mi < len(ob.data.materials) and ob.data.materials[mi] else ''
            role = ROLE_MAP[mat_name]
            assert role != 12 or grp in (5, 6, 7, 8), f"Role 12 only allowed on fixed calipers (groups 5-8), got grp={grp} on {ob.name}"
            # Remap used vertices
            used = sorted({vi for t in tris for vi in t})
            remap = {vi: i for i, vi in enumerate(used)}
            verts = []
            for vi in used:
                co = mw @ ob.data.vertices[vi].co
                verts.append([round(float(co.x), 6), round(float(co.y), 6), round(float(co.z), 6)])
            faces = [[remap[t[0]], remap[t[1]], remap[t[2]]] for t in tris]
            # Check smooth shading
            smooth = any(ob.data.polygons[tri.polygon_index].use_smooth for tri in ob.data.loop_triangles if tri.material_index == mi)
            cat = 'interior' if ob.name.startswith('INTERIOR') else ('wheel' if 1 <= grp <= 4 else ('caliper' if 5 <= grp <= 8 else 'body'))
            parts.append(dict(
                name=ob.name if len(by_mat) == 1 else f"{ob.name}__{mat_name}",
                material=mat_name,
                category=cat,
                group=grp,
                role=role,
                smooth=smooth,
                vertices=verts,
                faces=faces,
            ))

    # Add Front & Rear dynamic license plates (role 28, exactly 8 vertices / 4 triangles total).
    # Front plate: X in [-0.202, +0.202], Y = -2.296 (proud of fascia, inside -2.3445 nose lip), Z in [0.345, 0.460]
    parts.append(dict(
        name='Front registration UV',
        material='Registration plate',
        category='registration',
        group=0,
        role=28,
        smooth=False,
        vertices=[[-0.202, -2.296, 0.345], [0.202, -2.296, 0.345], [0.202, -2.296, 0.460], [-0.202, -2.296, 0.460]],
        faces=[[0, 1, 2], [0, 2, 3]],
        uv=[[0, 0], [1, 0], [1, 1], [0, 1]],
    ))
    # Rear plate: X in [-0.202, +0.202], Y = +2.313 (inside rear plate recess, inside +2.3445 tail lip), Z in [0.4375, 0.5525]
    parts.append(dict(
        name='Rear registration UV',
        material='Registration plate',
        category='registration',
        group=0,
        role=28,
        smooth=False,
        vertices=[[-0.202, 2.313, 0.4375], [0.202, 2.313, 0.4375], [0.202, 2.313, 0.5525], [-0.202, 2.313, 0.5525]],
        faces=[[0, 2, 1], [0, 3, 2]],
        uv=[[1, 0], [0, 0], [0, 1], [1, 1]],
    ))
    return parts

def batch_for_glb(lod_name):
    """Batch objects by (parent, materials) while preserving SUSP_*/WHEEL_* hierarchy and all PBR materials."""
    groups = {}
    for ob in list(bpy.context.scene.objects):
        if ob.type == 'MESH':
            mats = tuple(m.name for m in ob.data.materials)
            groups.setdefault((ob.parent, mats), []).append(ob)
    for (parent, mats), obs in groups.items():
        if len(obs) < 2:
            continue
        obs.sort(key=lambda o: o.name)
        bpy.ops.object.select_all(action='DESELECT')
        for o in obs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = obs[0]
        bpy.ops.object.join()
        prefix = 'LOD2_' if lod_name == 'far' else 'BATCH_'
        obs[0].name = prefix + (parent.name if parent else 'BODY') + '_' + mats[0]

def build_lod(lod_name):
    cfg = LOD_CFG[lod_name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(SRC_GLB))
    bpy.context.view_layer.update()

    mats = {m.name: m for m in bpy.data.materials}

    # Remove original wheel/suspension hierarchy (we rebuild parametrically with clean clearances)
    to_remove = []
    for ob in list(bpy.context.scene.objects):
        if ob.name.startswith(('SUSP_', 'WHEEL_')) or (ob.parent is not None):
            to_remove.append(ob)
        elif cfg['drop_far_detail'] and any(k in ob.name for k in ('Mirror support', 'Mirror housing', 'Mirror glass', 'Door flush handle')):
            to_remove.append(ob)
    for ob in to_remove:
        if ob.name in bpy.data.objects:
            bpy.data.objects.remove(ob, do_unlink=True)

    # Rotate every body mesh into engine coordinates (+X driver left, -Y forward, +Z up) and bake transform
    for ob in list(bpy.context.scene.objects):
        if ob.type != 'MESH':
            continue
        M = ROT_Z90 @ ob.matrix_world
        ob.data.transform(M)
        ob.matrix_world = Matrix.Identity(4)
        # Fix invisible B_ARCH inner return: keep outer arch edge 100% attached to A_SIDE,
        # fold the inner return edge upward (+33 mm relative to old -8 mm droop) in wheel-arch zones
        # so it no longer encroaches on tyre travel while visible outer arch line stays untouched.
        if 'B_ARCH' in ob.name:
            # Identify inner-edge vertices vs outer-edge vertices by comparing radial X at same Y.
            # Original B_ARCH is a quad strip with outer edge |x_out| and inner edge |x_in| = |x_out| - 0.027, z_in = z_out - 0.008.
            by_y = {}
            for v in ob.data.vertices:
                key = round(v.co.y, 4)
                by_y.setdefault(key, []).append(v)
            for key, vs in by_y.items():
                if len(vs) >= 2:
                    max_ax = max(abs(v.co.x) for v in vs)
                    for v in vs:
                        if abs(v.co.x) < max_ax - 0.010:
                            # Inner return vertex! In arch zones, lift above outer edge instead of drooping -8 mm
                            in_f = abs(v.co.y + 1.400) < 0.45
                            in_r = abs(v.co.y - 1.400) < 0.43
                            if in_f or in_r:
                                v.co.z += 0.036  # from z_out - 0.008 to z_out + 0.028 (cleanly tucked up inside fender)
            ob.data.update()

        # Trim invisible front undertray wheel-cutout width slightly so full-lock droop stays clear to -220 mm
        if 'C_Undertray' in ob.name:
            for v in ob.data.vertices:
                if -2.00 < v.co.y < -0.88 and abs(v.co.x) > 0.49:
                    v.co.x = math.copysign(0.49, v.co.x)
            ob.data.update()

        # Clean degenerate triangles before any decimation
        clean_mesh_object(ob, area_eps=1e-9, weld_eps=5e-5)

    # Verify steering wheel is on +X (LHD)
    st = bpy.data.objects.get('INTERIOR steering ring')
    assert st is not None, "Missing steering ring"
    xs = [v.co.x for v in st.data.vertices]
    assert min(xs) > 0.0, f"Steering wheel not on +X: [{min(xs)}, {max(xs)}]"

    # Body LOD decimation (lock all boundary & wheel-arch vertices so bbox and outer arch never drift!)
    if cfg['body_decimate'] is not None:
        ratio = cfg['body_decimate']
        for ob in list(bpy.context.scene.objects):
            if ob.type != 'MESH':
                continue
            if cfg['drop_far_detail'] and ob.name.startswith('INTERIOR'):
                bpy.data.objects.remove(ob, do_unlink=True)
                continue
            # Never decimate B_ARCH inner return (530 tris/side, defines wheelhouse lip)
            if 'B_ARCH' in ob.name:
                continue
            if len(ob.data.polygons) <= 120:
                continue
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            bm.verts.ensure_lookup_table()
            bndry = {v.index for v in bm.verts if v.is_boundary}
            bm.free()
            ok_ids = []
            for v in ob.data.vertices:
                if v.index in bndry:
                    continue
                if 'A_SIDE' in ob.name:
                    near_f = (abs(v.co.y + 1.4) < 0.48) and (v.co.z < 0.85)
                    near_r = (abs(v.co.y - 1.4) < 0.46) and (v.co.z < 0.83)
                    if near_f or near_r:
                        continue
                ok_ids.append(v.index)
            if len(ok_ids) > 20:
                vg = ob.vertex_groups.new(name='decimate_ok')
                vg.add(ok_ids, 1.0, 'REPLACE')
                mod = ob.modifiers.new('LOD', 'DECIMATE')
                mod.ratio = ratio
                mod.vertex_group = 'decimate_ok'
                mod.use_collapse_triangulate = True
                bpy.context.view_layer.objects.active = ob
                bpy.ops.object.modifier_apply(modifier=mod.name)
                ob.vertex_groups.clear()
                clean_mesh_object(ob, area_eps=1e-9, weld_eps=5e-5)

    # Rebuild parametric wheel assemblies and U-shaped calipers
    for wname, side, hy, wr, tw, trk, dr in WHEELS:
        build_wheel_assembly(wname, side, hy, wr, tw, trk, dr, cfg, mats)

    # Export parts.json BEFORE batching (keeps individual part names for QA & collision hull)
    parts = extract_parts(lod_name)
    lod_dir = OUT / lod_name
    lod_dir.mkdir(parents=True, exist_ok=True)
    (lod_dir / 'parts.json').write_text(json.dumps(parts))

    # Batch and export PBR GLB (engine coords, all 14 PBR materials preserved)
    batch_for_glb(lod_name)
    glb_path = OUT / f'BMW-i8-v2-{lod_name}.glb'
    bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format='GLB', export_apply=True)

    tris = sum(len(p['faces']) for p in parts)
    print(f"[build_v2] {lod_name}: parts={len(parts)}, tris={tris}, glb={glb_path.stat().st_size} bytes", flush=True)

for lod in ('near', 'mid', 'far'):
    build_lod(lod)
