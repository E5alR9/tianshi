"""Build BMW i8 Coupe (2014) v6 Stage 1 (from-scratch body shell + closed cabin placeholder).

100% self-contained: zero reuse of legacy body/cabin meshes.
Reuses exact v4 parametric wheel assemblies (FL/FR/RL/RR + U-calipers) and exact 14 PBR materials.

Usage:
  blender -b --disable-autoexec --factory-startup -t 4 --python-exit-code 1 \
    --python build_v6.py -- <out_dir> <glb_out_dir>
"""
import bpy, bmesh, json, math, sys
from pathlib import Path

args = sys.argv[sys.argv.index('--') + 1:]
OUT = Path(args[0]).resolve()
GLB_OUT = Path(args[1]).resolve() if len(args) > 1 else OUT
OUT.mkdir(parents=True, exist_ok=True)
GLB_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v6_body_shell

# Exact 14 PBR materials from v4 (no new global materials!)
MAT_SPECS = {
    'Brake & rear light':          ((0.720, 0.025, 0.015, 1.0), 0.25, 0.24, 1.0),
    'Caliper orange':              ((0.920, 0.190, 0.025, 1.0), 0.30, 0.30, 1.0),
    'Ceramic brake':               ((0.240, 0.220, 0.190, 1.0), 0.50, 0.36, 1.0),
    'Cockpit charcoal upholstery': ((0.028, 0.030, 0.038, 1.0), 0.00, 0.58, 1.0),
    'Cockpit seat inserts':        ((0.080, 0.100, 0.120, 1.0), 0.00, 0.48, 1.0),
    'Cool white LED':              ((0.780, 0.910, 1.000, 1.0), 0.15, 0.15, 1.0),
    'Dark laminated glass':        ((0.026, 0.048, 0.068, 1.0), 0.20, 0.13, 0.72),
    'Electric blue accent':        ((0.017, 0.300, 0.680, 1.0), 0.55, 0.23, 1.0),
    'Ionic silver white':          ((0.700, 0.760, 0.820, 1.0), 0.43, 0.27, 1.0),
    'Machined metal':              ((0.380, 0.400, 0.440, 1.0), 0.85, 0.21, 1.0),
    'Painted panel gap':           ((0.110, 0.130, 0.150, 1.0), 0.20, 0.45, 1.0),
    'Recessed intake':             ((0.007, 0.009, 0.012, 1.0), 0.00, 0.52, 1.0),
    'Satin exposed carbon':        ((0.023, 0.027, 0.032, 1.0), 0.33, 0.27, 1.0),
    'Tyre rubber':                 ((0.016, 0.018, 0.020, 1.0), 0.00, 0.72, 1.0),
}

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

WHEEL_GROUP = {'FR': 1, 'FL': 2, 'RR': 3, 'RL': 4}
CALIPER_GROUP = {'FR': 5, 'FL': 6, 'RR': 7, 'RL': 8}

# Exact v4 wheel specs (aligned to 2014 BMW i8 Coupe)
WHEELS = [
    ('FL', +1, -1.400, 0.35150, 0.195, 1.644, 0.170),
    ('FR', -1, -1.400, 0.35150, 0.195, 1.644, 0.170),
    ('RL', +1, +1.400, 0.35075, 0.215, 1.721, 0.165),
    ('RR', -1, +1.400, 0.35075, 0.215, 1.721, 0.165),
]
INCHR = 0.254

LOD_CFG = {
    'near': dict(tire_seg=48, disc_seg=36, hub_seg=24, lug_seg=10, cal_seg=8),
    'mid':  dict(tire_seg=32, disc_seg=24, hub_seg=16, lug_seg=8,  cal_seg=6),
    'far':  dict(tire_seg=24, disc_seg=18, hub_seg=12, lug_seg=6,  cal_seg=4),
}

def create_pbr_materials():
    mats = {}
    for name, (base, met, rgh, alpha) in MAT_SPECS.items():
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        bsdf.inputs['Base Color'].default_value = base
        bsdf.inputs['Metallic'].default_value = met
        bsdf.inputs['Roughness'].default_value = rgh
        if 'Alpha' in bsdf.inputs:
            bsdf.inputs['Alpha'].default_value = alpha
        mats[name] = mat
    return mats

def clean_mesh_object(ob, area_eps=1e-9, weld_eps=5e-5, triangulate=False):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    if triangulate:
        bmesh.ops.triangulate(bm, faces=list(bm.faces))
    if weld_eps > 0:
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=weld_eps)
    bad = [f for f in bm.faces if len(f.verts) < 3 or f.calc_area() < area_eps]
    if bad:
        bmesh.ops.delete(bm, geom=bad, context='FACES')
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
    clean_mesh_object(ob, area_eps=1e-9, weld_eps=0.0, triangulate=False)
    return ob

def lathe_x(name, profile, radial, mat, parent):
    verts, rings = [], []
    for x, r in profile:
        if r <= 1e-7:
            rings.append([len(verts)])
            verts.append((x, 0.0, 0.0))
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
                i2 = (i + 1) % radial
                faces.append((a[i], b[i], b[i2], a[i2]))
    ob = make_mesh_obj(name, verts, faces, mat, True, parent)
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(ob.data); bm.free(); ob.data.update()
    return ob

def build_u_caliper(name, side, x_disc_in, x_disc_out, x_spoke_in, disc_r, cal_seg, mat, parent):
    r_inner = disc_r - 0.048
    r_outer = disc_r + 0.008
    r_bridge = disc_r + 0.026
    x_in_back = x_disc_in - 0.018
    x_in_face = x_disc_in - 0.003
    x_out_face = x_disc_out + 0.003
    x_out_front = x_spoke_in - 0.004
    assert x_out_front > x_out_face + 0.004
    sec = [
        (x_in_back, r_inner), (x_in_face, r_inner), (x_in_face, r_outer),
        (x_out_face, r_outer), (x_out_face, r_inner), (x_out_front, r_inner),
        (x_out_front, r_bridge), (x_in_back, r_bridge),
    ]
    n_sec = len(sec)
    a0, a1 = 0.14, 0.72
    verts, rings = [], []
    for k in range(cal_seg + 1):
        a = a0 + (a1 - a0) * (k / cal_seg)
        ca, sa = math.cos(a), math.sin(a)
        start = len(verts)
        for sx, sr in sec:
            verts.append((side * sx, sr * ca, sr * sa))
        rings.append(list(range(start, start + n_sec)))
    faces = []
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for j in range(n_sec):
            j2 = (j + 1) % n_sec
            faces.append((r0[j], r1[j], r1[j2], r0[j2]))
    for end_ring, rev in ((rings[0], True), (rings[-1], False)):
        q1 = (end_ring[0], end_ring[1], end_ring[2], end_ring[7])
        q2 = (end_ring[2], end_ring[3], end_ring[6], end_ring[7])
        q3 = (end_ring[3], end_ring[4], end_ring[5], end_ring[6])
        for q in (q1, q2, q3):
            faces.append(q[::-1] if rev else q)
    ob = make_mesh_obj(name, verts, faces, mat, False, parent)
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(ob.data); bm.free(); ob.data.update()
    return ob

def build_wheel_assembly(wname, side, hy, wheel_r, tyrew, track, disc_r, cfg, mats):
    hx = side * track * 0.5
    steer = bpy.data.objects.new('SUSP_' + wname, None)
    steer.location = (hx, hy, wheel_r)
    bpy.context.collection.objects.link(steer)
    root = bpy.data.objects.new('WHEEL_' + wname, None)
    root.parent = steer
    bpy.context.collection.objects.link(root)

    w = tyrew * 0.5
    s = wheel_r - INCHR
    tire_prof = [
        (-w + 0.015, INCHR), (-w + 0.004, INCHR + s * 0.34), (-w + 0.004, INCHR + s * 0.72),
        (-w + 0.022, wheel_r), (w - 0.022, wheel_r), (w - 0.004, INCHR + s * 0.72),
        (w - 0.004, INCHR + s * 0.34), (w - 0.015, INCHR), (-w + 0.015, INCHR),
    ]
    lathe_x('K_Tire_' + wname, tire_prof, cfg['tire_seg'], mats['Tyre rubber'], root)

    out = side * (w - 0.018)
    rim_prof = [
        (-out, INCHR - 0.025), (-out, INCHR + 0.002),
        (out - side * 0.008, INCHR + 0.002), (out + side * 0.004, INCHR),
        (out + side * 0.004, INCHR - 0.014), (out - side * 0.010, INCHR - 0.014),
        (out - side * 0.012, INCHR - 0.005), (out - side * 0.045, INCHR - 0.005),
        (out - side * 0.050, INCHR - 0.018),
    ]
    lathe_x('L_Rim_' + wname, rim_prof, cfg['tire_seg'], mats['Machined metal'], root)

    disc_prof = [
        (out - side * 0.048, 0.052), (out - side * 0.048, disc_r),
        (out - side * 0.060, disc_r), (out - side * 0.060, 0.052), (out - side * 0.048, 0.052),
    ]
    lathe_x('M_Disc_' + wname, disc_prof, cfg['disc_seg'], mats['Ceramic brake'], root)

    hub_prof = [(out - side * 0.035, 0.0), (out - side * 0.035, 0.067), (out, 0.067), (out, 0.0)]
    lathe_x('M_Hub_' + wname, hub_prof, cfg['hub_seg'], mats['Machined metal'], root)

    sp_verts, sp_faces = [], []
    for i in range(5):
        theta = i * 2.0 * math.pi / 5.0
        for offset in (-0.095, 0.095):
            a = theta + offset; b = theta + 0.01
            ring = [
                (out - side * 0.016, 0.066 * math.cos(b - 0.074), 0.066 * math.sin(b - 0.074)),
                (out - side * 0.016, 0.071 * math.cos(b + 0.074), 0.071 * math.sin(b + 0.074)),
                (out, (INCHR - 0.018) * math.cos(a + 0.062), (INCHR - 0.018) * math.sin(a + 0.062)),
                (out, (INCHR - 0.018) * math.cos(a - 0.062), (INCHR - 0.018) * math.sin(a - 0.062)),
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

    for i in range(5):
        a = i * 2.0 * math.pi / 5.0
        lug_prof = [(out + side * 0.002, 0.0), (out + side * 0.002, 0.009), (out + side * 0.009, 0.009), (out + side * 0.009, 0.0)]
        lug = lathe_x(f'L_Lug_{wname}_{i}', lug_prof, cfg['lug_seg'], mats['Machined metal'], root)
        lug.location = (0.0, 0.044 * math.cos(a), 0.044 * math.sin(a))

    out_abs = w - 0.018
    build_u_caliper('M_Caliper_' + wname, side, out_abs - 0.060, out_abs - 0.048, out_abs - 0.030,
                    disc_r, cfg['cal_seg'], mats['Caliper orange'], steer)

def extract_parts(lod_name):
    bpy.context.view_layer.update()
    parts = []
    for ob in sorted(bpy.context.scene.objects, key=lambda o: o.name):
        if ob.type != 'MESH' or len(ob.data.polygons) == 0:
            continue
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
        by_mat = {}
        for tri in ob.data.loop_triangles:
            by_mat.setdefault(tri.material_index, []).append(tuple(tri.vertices))
        for mi, tris in sorted(by_mat.items()):
            mat_name = ob.data.materials[mi].name
            role = ROLE_MAP[mat_name]
            assert role != 12 or grp in (5, 6, 7, 8), f"Role 12 violation: grp={grp} on {ob.name}"
            used = sorted({vi for t in tris for vi in t})
            remap = {vi: i for i, vi in enumerate(used)}
            verts = []
            for vi in used:
                co = mw @ ob.data.vertices[vi].co
                verts.append([round(float(co.x), 6), round(float(co.y), 6), round(float(co.z), 6)])
            faces = [[remap[t[0]], remap[t[1]], remap[t[2]]] for t in tris]
            smooth = any(ob.data.polygons[tri.polygon_index].use_smooth for tri in ob.data.loop_triangles if tri.material_index == mi)
            cat = 'cabin' if ob.name.startswith('V6_CABIN') else ('wheel' if 1 <= grp <= 4 else ('caliper' if 5 <= grp <= 8 else 'body'))
            parts.append(dict(
                name=ob.name if len(by_mat) == 1 else f"{ob.name}__{mat_name}",
                material=mat_name, category=cat, group=grp, role=role, smooth=smooth,
                vertices=verts, faces=faces,
            ))

    # Front & Rear dynamic license plates (role 28, exact 8 vertices / 4 triangles total)
    parts.append(dict(
        name='Front registration UV', material='Registration plate', category='registration',
        group=0, role=28, smooth=False,
        vertices=[[-0.202, -2.332, 0.305], [0.202, -2.332, 0.305], [0.202, -2.332, 0.420], [-0.202, -2.332, 0.420]],
        faces=[[0, 1, 2], [0, 2, 3]], uv=[[0, 0], [1, 0], [1, 1], [0, 1]],
    ))
    parts.append(dict(
        name='Rear registration UV', material='Registration plate', category='registration',
        group=0, role=28, smooth=False,
        vertices=[[-0.202, 2.318, 0.440], [0.202, 2.318, 0.440], [0.202, 2.318, 0.555], [-0.202, 2.318, 0.555]],
        faces=[[0, 2, 1], [0, 3, 2]], uv=[[1, 0], [0, 0], [0, 1], [1, 1]],
    ))
    return parts

def build_lod(lod_name):
    cfg = LOD_CFG[lod_name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = create_pbr_materials()

    # Build from-scratch Stage 1 body shell + separate closed-roof cabin placeholder
    v6_body_shell.build_all_v6_stage1(mats, lod_name=lod_name)

    # Verify LHD steering placeholder is on +X
    st = bpy.data.objects.get('V6_CABIN_SteeringPlaceholder_LHD')
    assert st is not None
    xs = [v.co.x for v in st.data.vertices]
    assert min(xs) > 0.0, f"Steering wheel not on +X: {min(xs)}..{max(xs)}"

    # Build exact v4 wheel assemblies & fixed orange calipers
    for wname, side, hy, wr, tw, trk, dr in WHEELS:
        build_wheel_assembly(wname, side, hy, wr, tw, trk, dr, cfg, mats)

    # Save editable .blend on near LOD (clean quad topology, separate V6_BODY_* and V6_CABIN_* objects!)
    if lod_name == 'near':
        blend_path = GLB_OUT / 'BMW-i8-v6.blend'
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
        print(f"[build_v6] saved {blend_path} ({blend_path.stat().st_size} bytes)", flush=True)

    # Extract parts.json for deterministic .bin export
    parts = extract_parts(lod_name)
    lod_dir = OUT / lod_name
    lod_dir.mkdir(parents=True, exist_ok=True)
    (lod_dir / 'parts.json').write_text(json.dumps(parts))

    # Export PBR GLB (preserving separate V6_BODY_*, V6_CABIN_*, WHEEL_*, SUSP_* hierarchy)
    glb_path = GLB_OUT / f'BMW-i8-v6-{lod_name}.glb'
    bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format='GLB', export_apply=True)

    tris = sum(len(p['faces']) for p in parts)
    print(f"[build_v6] {lod_name}: parts={len(parts)}, tris={tris}, glb={glb_path.stat().st_size} bytes", flush=True)

for lod in ('near', 'mid', 'far'):
    build_lod(lod)
