"""Build BMW i8 Coupe (2014) v2 clean geometry, PBR GLBs and parts.json for near/mid/far.

Usage:
  blender -b --disable-autoexec --factory-startup -t 4 --python-exit-code 1 \
    --python build_v3.py -- <editable_glb> <out_dir>
"""
import bpy, bmesh, json, math, sys, hashlib
from pathlib import Path
from mathutils import Vector, Matrix
import numpy as np

args = sys.argv[sys.argv.index('--') + 1:]
SRC_GLB = Path(args[0]).resolve()
OUT = Path(args[1]).resolve()
GLB_OUT = Path(args[2]).resolve() if len(args) > 2 else OUT
OUT.mkdir(parents=True, exist_ok=True)
GLB_OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import v5_panels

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
        vertices=[[-0.202, -2.318, 0.310], [0.202, -2.318, 0.310], [0.202, -2.318, 0.425], [-0.202, -2.318, 0.425]],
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
        elif cfg['drop_far_detail'] and any(k in ob.name for k in ('Door flush handle',)):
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

    apply_v5(lod_name, cfg, mats)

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
    glb_path = GLB_OUT / f'BMW-i8-v5-{lod_name}.glb'
    bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format='GLB', export_apply=True)

    tris = sum(len(p['faces']) for p in parts)
    print(f"[build_v5] {lod_name}: parts={len(parts)}, tris={tris}, glb={glb_path.stat().st_size} bytes", flush=True)


# ---------------------------------------------------------------------------
# v3 appearance edits (visual only). Applied per LOD after v2 cleanup/decimation,
# before parts extraction. Engine coordinates: +X left, -Y forward, +Z up.
# ---------------------------------------------------------------------------
V3_HALF_WIDTH = 0.971

def _smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3.0 - 2.0 * t)

def _side_objects():
    return [ob for ob in bpy.context.scene.objects if ob.type == 'MESH']

def _rear_lip_profile(side_ob):
    """Return arrays (ys, lip_x, lip_z, shoulder_x, shoulder_z) for one A_SIDE object."""
    V = np.array([v.co[:] for v in side_ob.data.vertices])
    ys = np.unique(np.round(V[:, 1], 4))
    out = []
    for y in ys:
        if not (0.95 < y < 1.86):
            continue
        s = V[np.abs(V[:, 1] - y) < 1e-4]
        ax = np.abs(s[:, 0])
        outer = s[ax > 0.80]
        if len(outer) == 0:
            continue
        cand = outer[(outer[:, 2] < 0.85) & (outer[:, 2] > 0.40)]
        if len(cand) == 0:
            continue  # outside the arch opening the lowest outer point is the rocker bottom
        lip = cand[cand[:, 2].argmin()]
        sh = s[ax.argmax()]
        out.append((y, abs(lip[0]), lip[2], abs(sh[0]), sh[2]))
    return np.array(out)

def v3_rear_fender(log):
    profiles = {}
    for ob in _side_objects():
        if ob.name.startswith('A_SIDE shoulder and fixed rocker'):
            side = 1 if ob.name.endswith('-1') else -1
            profiles[side] = _rear_lip_profile(ob)
    moved = {}
    trim_orig = {}
    for ob in _side_objects():
        n = 0
        mw = ob.matrix_world
        inv = mw.inverted()
        is_trim = ob.name.startswith('i8 black side air curtain') or ob.name.startswith('blue lower sill accent')
        if is_trim:
            trim_orig[ob.name] = [tuple(mw @ v.co) for v in ob.data.vertices]
        for v in ob.data.vertices:
            w = mw @ v.co
            side = 1 if w.x >= 0 else -1
            prof = profiles.get(side)
            if prof is None:
                continue
            if is_trim:
                v.co = inv @ Vector(trim_orig[ob.name][v.index])
                continue  # keep trim at its original position
            y = w.y
            if y < 0.62 or y > 2.00:
                continue
            wy = _smooth((y - 0.62) / 0.36) * (1.0 - _smooth((y - 1.78) / 0.22))
            if wy <= 0:
                continue
            lip_x = float(np.interp(y, prof[:, 0], prof[:, 1], left=prof[0, 1], right=prof[-1, 1]))
            lip_z = float(np.interp(y, prof[:, 0], prof[:, 2]))
            sh_x = float(np.interp(y, prof[:, 0], prof[:, 3]))
            sh_z = float(np.interp(y, prof[:, 0], prof[:, 4]))
            ax = abs(w.x)
            # smooth lateral falloff: a hard cutoff tore the sill/arch junction
            wx_in = _smooth((ax - (lip_x - 0.075)) / 0.063)
            if wx_in <= 0:
                continue  # deep inboard surfaces (inner liner) stay
            if w.z >= sh_z:
                wz = 0.0
            elif w.z >= lip_z - 0.05:
                wz = 1.0 if w.z <= lip_z else 1.0 - (w.z - lip_z) / max(sh_z - lip_z, 1e-6)
            else:
                wz = _smooth((w.z - 0.50) / max(lip_z - 0.05 - 0.50, 1e-6))
            # ahead of the rear arch the curtain top (~z 0.50) must stay in front of the body
            if y < 1.10 and w.z < 0.58:
                wz *= _smooth((w.z - 0.51) / 0.07)
            delta = wy * wz * wx_in * max(0.0, V3_HALF_WIDTH - lip_x)
            if delta <= 1e-7:
                continue
            new_ax = min(V3_HALF_WIDTH, ax + delta)
            w.x = side * new_ax
            v.co = inv @ w
            n += 1
        if n:
            ob.data.update()
            moved[ob.name] = n
    # Side curtain / sill accent: every vertex of a y-station gets the same
    # outward shift as the station's upper edge, so the insert translates
    # instead of twisting into a flap.
    for ob in _side_objects():
        continue  # trim stays at original position
        if ob.name not in trim_orig:
            continue
        mw = ob.matrix_world
        inv = mw.inverted()
        W = [Vector(t) for t in trim_orig[ob.name]]
        stations = {}
        for i, w in enumerate(W):
            stations.setdefault(round(w.y, 3), []).append(i)
        for key, ids in stations.items():
            top = max(ids, key=lambda i: W[i].z)
            w = W[top]
            side = 1 if w.x >= 0 else -1
            prof = profiles.get(side)
            if prof is None:
                continue
            y = w.y
            if y < 0.62 or y > 2.00:
                continue
            wy = _smooth((y - 0.62) / 0.36) * (1.0 - _smooth((y - 1.78) / 0.22))
            lip_x = float(np.interp(y, prof[:, 0], prof[:, 1], left=prof[0, 1], right=prof[-1, 1]))
            lip_z = float(np.interp(y, prof[:, 0], prof[:, 2]))
            sh_z = float(np.interp(y, prof[:, 0], prof[:, 4]))
            if w.z >= sh_z:
                wz = 0.0
            elif w.z >= lip_z - 0.05:
                wz = 1.0 if w.z <= lip_z else 1.0 - (w.z - lip_z) / max(sh_z - lip_z, 1e-6)
            else:
                wz = _smooth((w.z - 0.50) / max(lip_z - 0.05 - 0.50, 1e-6))
            # ahead of the rear arch the curtain top (~z 0.50) must stay in front of the body
            if y < 1.10 and w.z < 0.58:
                wz *= _smooth((w.z - 0.51) / 0.07)
            dx = wy * wz * max(0.0, V3_HALF_WIDTH - lip_x)
            if dx <= 1e-7:
                continue
            for i in ids:
                wi = W[i].copy()
                sd = 1 if wi.x >= 0 else -1
                wi.x = sd * min(V3_HALF_WIDTH, abs(wi.x) + dx)
                ob.data.vertices[i].co = inv @ wi
        ob.data.update()
    log['rear_fender_moved_vertices'] = moved

def v3_curtain_follow(log):
    """Keep the black side curtain just outside the widened rear fender.
    Each curtain vertex takes the outward shift of the nearest fender vertex,
    and never sits inboard of that fender surface."""
    from mathutils.bvhtree import BVHTree
    moved = {}
    sides = {}
    for ob in _side_objects():
        if ob.name.startswith('A_SIDE shoulder and fixed rocker'):
            sides[1 if ob.name.endswith('-1') else -1] = ob
    for ob in _side_objects():
        if not ob.name.startswith('i8 black side air curtain'):
            continue
        mw = ob.matrix_world
        inv = mw.inverted()
        W = [mw @ v.co for v in ob.data.vertices]
        side = 1 if sum(w.x for w in W) >= 0 else -1
        body = sides.get(side)
        if body is None:
            continue
        bm = body.matrix_world
        BV = [bm @ v.co for v in body.data.vertices]
        n = 0
        for i, w in enumerate(W):
            if not (0.62 < w.y < 1.12):
                continue
            near = [b for b in BV if abs(b.x) > 0.70 and abs(b.y - w.y) < 0.03 and abs(b.z - w.z) < 0.012]
            if not near:
                continue
            b = max(near, key=lambda q: abs(q.x))
            # displacement of that body vertex is unknown; use its current x
            target = abs(b.x) + 0.002
            if target > abs(w.x) + 1e-5:
                w2 = w.copy()
                w2.x = side * min(V3_HALF_WIDTH, target)
                ob.data.vertices[i].co = inv @ w2
                n += 1
        ob.data.update()
        moved[ob.name] = n
    log['curtain_follow'] = moved

def v3_front_corner(log):
    moved = {}
    for ob in _side_objects():
        n = 0
        mw = ob.matrix_world
        inv = mw.inverted()
        for v in ob.data.vertices:
            w = mw @ v.co
            ax = abs(w.x)
            if w.y > -2.02 or ax < 0.66 or w.z > 0.72:
                continue
            wx = _smooth((ax - 0.66) / 0.20)
            wy = _smooth((-2.02 - w.y) / 0.10)
            wzt = _smooth((w.z - 0.12) / 0.10) * (1.0 - _smooth((w.z - 0.60) / 0.12))
            wgt = wx * wy * wzt
            if wgt <= 0:
                continue
            w.y += 0.085 * wgt
            w.x -= math.copysign(0.030 * wgt * _smooth((ax - 0.74) / 0.12), w.x)
            v.co = inv @ w
            n += 1
        if n:
            ob.data.update()
            moved[ob.name] = n
    log['front_corner_moved_vertices'] = moved

def _buttress_sections(objs):
    pts = []
    for ob in objs:
        mw = ob.matrix_world
        for v in ob.data.vertices:
            pts.append(tuple(mw @ v.co))
    P = np.unique(np.round(np.array(pts), 5), axis=0)
    secs = []
    for y in np.unique(np.round(P[:, 1], 4)):
        s = P[np.abs(P[:, 1] - y) < 1e-4]
        if len(s) < 4:
            continue
        ax = np.abs(s[:, 0])
        inner = s[ax <= np.median(ax)]
        outer = s[ax > np.median(ax)]
        if len(inner) < 2 or len(outer) < 2:
            continue
        it = inner[inner[:, 2].argmax()]; ib = inner[inner[:, 2].argmin()]
        ot = outer[outer[:, 2].argmax()]; ob_ = outer[outer[:, 2].argmin()]
        secs.append(dict(y=float(y), it=it, ib=ib, ot=ot, ob=ob_))
    return secs

def v3_buttress(log):
    from mathutils.bvhtree import BVHTree
    made = []
    for side, tag in ((1, '-1'), (-1, '1')):
        names = [f'Flying buttress {k} {tag}' for k in ('inner', 'outer', 'top', 'underside')]
        objs = [bpy.data.objects.get(n) for n in names]
        if any(o is None for o in objs):
            continue
        secs = _buttress_sections(objs)
        if len(secs) < 4:
            continue
        mats = {k: objs[i].data.materials[0] for i, k in enumerate(('inner', 'outer', 'top', 'underside'))}
        ys = np.array([s['y'] for s in secs])
        y0, y1 = ys.min(), ys.max()
        # body reference for root blending: shoulder top near the buttress
        body = [o for o in _side_objects() if not o.name.startswith('Flying buttress')]
        verts = {k: [] for k in mats}
        faces = {k: [] for k in mats}
        N = 6  # samples across each surface
        stations = np.linspace(y0, y1, 29)
        rings = []
        for y in stations:
            g = lambda key, c: float(np.interp(y, ys, [s[key][c] for s in secs]))
            it = np.array([g('it', 0), y, g('it', 2)])
            ib = np.array([g('ib', 0), y, g('ib', 2)])
            ot = np.array([g('ot', 0), y, g('ot', 2)])
            ob_ = np.array([g('ob', 0), y, g('ob', 2)])
            u = (y - y0) / (y1 - y0)
            # fuller mid-section, tapered ends; crown on top, slight concave underside
            belly = math.sin(math.pi * u) ** 0.8
            ring = {}
            top = []
            for i in range(N + 1):
                t = i / N
                p = it * (1 - t) + ot * t
                p[2] += 0.006 * belly * math.sin(math.pi * t) ** 0.6
                top.append(p)
            under = []
            for i in range(N + 1):
                t = i / N
                p = ib * (1 - t) + ob_ * t
                p[2] += 0.006 * belly * math.sin(math.pi * t)
                under.append(p)
            outer = []
            for i in range(N + 1):
                t = i / N
                p = ot * (1 - t) + ob_ * t
                # rounded outer edge bulging outward
                p[0] += side * 0.003 * belly * math.sin(math.pi * t)
                outer.append(p)
            inner = []
            for i in range(N + 1):
                t = i / N
                p = it * (1 - t) + ib * t
                inner.append(p)
            rings.append(dict(top=top, under=under, outer=outer, inner=inner))
        def add_strip(key, a_list, b_list):
            base_a = len(verts[key]); 
            for p in a_list: verts[key].append(tuple(p))
            base_b = len(verts[key])
            for p in b_list: verts[key].append(tuple(p))
            m = len(a_list)
            for i in range(m - 1):
                faces[key].append((base_a + i, base_a + i + 1, base_b + i + 1, base_b + i))
        for r0, r1 in zip(rings[:-1], rings[1:]):
            add_strip('top', r0['top'], r1['top'])
            add_strip('underside', r0['under'], r1['under'])
            add_strip('outer', r0['outer'], r1['outer'])
            add_strip('inner', r0['inner'], r1['inner'])
        # end caps (front root and rear tip) on the outer material
        for ring, flip in ((rings[0], False), (rings[-1], True)):
            key = 'outer'
            loop = ring['top'] + ring['outer'][1:] + ring['under'][-2::-1] + ring['inner'][-2:0:-1]
            base = len(verts[key])
            for p in loop: verts[key].append(tuple(p))
            f = tuple(range(base, base + len(loop)))
            faces[key].append(f if not flip else f[::-1])
        for o in objs:
            bpy.data.objects.remove(o, do_unlink=True)
        for k in ('inner', 'outer', 'top', 'underside'):
            make_mesh_obj(f'Flying buttress {k} {tag}', verts[k], faces[k], mats[k], True, None)
            made.append(f'Flying buttress {k} {tag}')
    log['buttress_rebuilt'] = made

def v3_far_skirt(log):
    """mid/far: decimated A_SIDE has long planar triangles across the sill that
    poke out through the black side curtain (jagged boundary). Split those long
    edges and tuck the new vertices just behind the curtain surface."""
    import bmesh
    from mathutils.bvhtree import BVHTree
    fixed = {}
    for side, tag in ((1, '-1'), (-1, '1')):
        curtain = bpy.data.objects.get(f'i8 black side air curtain {tag}')
        sill = bpy.data.objects.get(f'blue lower sill accent {tag}')
        body = bpy.data.objects.get(f'A_SIDE shoulder and fixed rocker {tag}')
        if not curtain or not body:
            continue
        dg = bpy.context.evaluated_depsgraph_get()
        trees = [BVHTree.FromObject(o, dg) for o in (curtain, sill) if o]
        mw = body.matrix_world
        inv = mw.inverted()

        def in_zone(w):
            return -0.95 < w.y < 1.12 and 0.12 < w.z < 0.42 and abs(w.x) > 0.68

        bm = bmesh.new()
        bm.from_mesh(body.data)
        for _ in range(4):
            edges = []
            for e in bm.edges:
                if e.calc_length() < 0.06:
                    continue
                m = mw @ ((e.verts[0].co + e.verts[1].co) * 0.5)
                ends = [mw @ e.verts[0].co, mw @ e.verts[1].co]
                if in_zone(m) and all(q.z < 0.40 for q in ends):
                    edges.append(e)
            if not edges:
                break
            bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)
        bm.to_mesh(body.data)
        bm.free()
        body.data.update()

        def curtain_x(w):
            origin = Vector((side * 1.6, w.y, w.z))
            direction = Vector((-side, 0, 0))
            best = None
            for t in trees:
                hit = t.ray_cast(origin, direction, 2.0)
                if hit[0] is not None:
                    hx = hit[0].x
                    if best is None or abs(hx) > abs(best):
                        best = hx
            return best

        n = 0
        for v in body.data.vertices:
            w = mw @ v.co
            if not in_zone(w):
                continue
            best = curtain_x(w)
            if best is None:
                continue
            target = abs(best) - 0.003
            if abs(w.x) > target:
                w.x = side * target
                v.co = inv @ w
                n += 1
        body.data.update()
        fixed[tag] = n
    log['skirt_vertices_tucked_behind_curtain'] = fixed

def v3_curtain_rear(log):
    """Rear tip of the black side curtain climbs the front of the rear arch.
    The widened fender there sits outside the original curtain, so bring only
    those rear curtain vertices (z above the sill band) out to just past the
    fender. The lower curtain edge stays where it was."""
    from mathutils.bvhtree import BVHTree
    moved = {}
    for side, tag in ((1, '-1'), (-1, '1')):
        curtain = bpy.data.objects.get(f'i8 black side air curtain {tag}')
        body = bpy.data.objects.get(f'A_SIDE shoulder and fixed rocker {tag}')
        if not curtain or not body:
            continue
        dg = bpy.context.evaluated_depsgraph_get()
        tree = BVHTree.FromObject(body, dg)
        mw = curtain.matrix_world
        inv = mw.inverted()
        n = 0
        for v in curtain.data.vertices:
            w = mw @ v.co
            if not (0.90 < w.y < 1.12 and w.z > 0.47):
                continue
            hit = tree.ray_cast(Vector((side * 1.6, w.y, w.z)), Vector((-side, 0, 0)), 2.0)
            if hit[0] is None:
                continue
            target = min(V3_HALF_WIDTH, abs(hit[0].x) + 0.002)
            if abs(w.x) < target:
                w.x = side * target
                v.co = inv @ w
                n += 1
        curtain.data.update()
        moved[tag] = n
    log['curtain_rear_brought_out'] = moved

def apply_v5(lod_name, cfg, mats):
    log = {}
    bpy.context.view_layer.update()
    # 1. Preserve v3/v4 rear fender 0.970 m half-width, outer wheel-arch openings, and clean skirt boundary
    v3_rear_fender(log)
    v3_curtain_rear(log)
    v3_far_skirt(log)
    # 2. v5 seamless body shell retopology & weld (A_SIDE + A_BODY + continuous FRONT & REAR shells)
    v5_panels.v5_retopo_and_weld_shell(log, mats, make_mesh_obj, lod_name, clean_mesh_object)
    # 3. v5 closed cabin, roof, A-pillars, side windows, rear glass & stepped black glass engine louvers
    v5_panels.v5_rebuild_closed_cabin_and_louvers(log, mats, make_mesh_obj, lod_name)
    # 4. v5 floating C-pillar buttress with curved trailing wrap into taillight upper edge
    v5_panels.v5_rebuild_floating_buttress(log, mats, make_mesh_obj, lod_name)
    # 5. v5 exterior details conforming to the seamless welded shell
    v5_panels.v5_rebuild_front_side_rear_details(log, mats, make_mesh_obj, lod_name)
    # 6. Clean meshes and enforce exact factory length/width/height envelope
    for ob in list(bpy.context.scene.objects):
        if ob.type != 'MESH' or ob.name.startswith(('INTERIOR', 'Mirror ')):
            continue
        for v in ob.data.vertices:
            if v.co.y < -2.3445:
                v.co.y = -2.3445
            elif v.co.y > 2.3445:
                v.co.y = 2.3445
            if abs(v.co.x) > 0.971:
                v.co.x = math.copysign(0.971, v.co.x)
            if v.co.z > 1.293:
                v.co.z = 1.293
        ob.data.update()
        clean_mesh_object(ob, area_eps=1e-9, weld_eps=0.0)
    print('[build_v5]', lod_name, json.dumps(log), flush=True)
    return log

def _unused_apply_v3(lod_name, cfg):
    log = {}
    bpy.context.view_layer.update()
    v3_rear_fender(log)
    v3_curtain_rear(log)
    pass  # curtain stays original
    v3_front_corner(log)
    v3_buttress(log)
    v3_far_skirt(log)  # all LODs: keep body behind the side curtain
    for ob in _side_objects():
        clean_mesh_object(ob, area_eps=1e-9, weld_eps=0.0)
    print('[build_v3]', lod_name, json.dumps(log), flush=True)
    return log

for lod in ('near', 'mid', 'far'):
    build_lod(lod)
