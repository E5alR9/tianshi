"""Build .blend/.glb from parts.json and render Forza-style studio views + side-by-side comparisons."""
import bpy, json, sys, math
import numpy as np
from pathlib import Path
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
# Usage: blender -b -t 6 --python render_m2.py -- <parts_json> <out_dir> <prefix> <export_blend_glb:0|1> [views...]
parts_path = Path(args[0])
out_dir = Path(args[1])
prefix = args[2]
do_export = args[3] == '1'
req_views = args[4:] if len(args) > 4 else ['front34', 'rear34', 'side', 'close_nose', 'close_arch', 'close_rim']

out_dir.mkdir(parents=True, exist_ok=True)
parts = json.loads(parts_path.read_text())

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# Forza-style automotive studio materials mapped to game role IDs
# (R, G, B, metallic, roughness, clearcoat, emission_strength)
MAT_SPECS = {
    1:  (0.13, 0.39, 0.64, 0.30, 0.13, 1.0, 0.0),   # Authentic BMW Zandvoort Blue M2 clearcoat
    2:  (0.02, 0.03, 0.04, 0.05, 0.06, 1.0, 0.0),   # Tinted glazing
    3:  (0.025, 0.027, 0.030, 0.18, 0.18, 0.7, 0.0),# Gloss black Shadowline / M carbon trim
    4:  (0.035, 0.037, 0.040, 0.15, 0.42, 0.0, 0.0),# Dark structural composite
    5:  (0.018, 0.019, 0.020, 0.02, 0.65, 0.0, 0.0),# Rubber seals / wheel arch liners
    6:  (0.76, 0.79, 0.82, 0.94, 0.14, 0.3, 0.0),   # Diamond-cut polished aluminium / chrome tips
    7:  (0.56, 0.59, 0.62, 0.82, 0.24, 0.2, 0.0),   # Cast light alloy / brake rotor
    8:  (0.95, 0.98, 1.00, 0.00, 0.10, 0.5, 4.5),   # Bright white LED DRL / projector
    9:  (0.85, 0.04, 0.04, 0.05, 0.16, 0.8, 3.2),   # Red LED tail lens / reflector
    10: (0.016, 0.017, 0.019, 0.00, 0.74, 0.0, 0.0),# Tire rubber
    11: (0.05, 0.18, 0.58, 0.65, 0.22, 0.9, 0.0),   # BMW M Blue brake caliper
    12: (0.12, 0.13, 0.15, 0.72, 0.28, 0.2, 0.0),   # Dark gunmetal alloy barrel / hub
    13: (0.95, 0.34, 0.02, 0.05, 0.18, 0.6, 2.2),   # Amber corner marker LED
    14: (0.010, 0.012, 0.015, 0.10, 0.38, 0.0, 0.0),# Deep recess housing / shutline dark
    15: (0.04, 0.06, 0.08, 0.08, 0.06, 1.0, 0.0),   # Shadowline smoked headlamp glass
    16: (0.018, 0.020, 0.022, 0.08, 0.55, 0.0, 0.0),# Grille radiator core
    19: (0.020, 0.022, 0.024, 0.15, 0.48, 0.0, 0.0),# Underbody / diffuser fins
    25: (0.03, 0.033, 0.037, 0.14, 0.45, 0.0, 0.0),
    26: (0.64, 0.68, 0.72, 0.10, 0.22, 0.0, 0.0),
    27: (0.022, 0.025, 0.030, 0.20, 0.35, 0.0, 0.0),# Plate frame
    28: (0.82, 0.84, 0.86, 0.05, 0.40, 0.0, 0.0),   # Plate UV
}

mats = {}
for role, (r, g, b, met, rough, coat, emit) in MAT_SPECS.items():
    m = bpy.data.materials.new(f'role_{role:02d}')
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (r, g, b, 1.0)
    bsdf.inputs['Metallic'].default_value = met
    bsdf.inputs['Roughness'].default_value = rough
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = coat
        bsdf.inputs['Coat Roughness'].default_value = 0.05
    if emit > 0 and 'Emission Strength' in bsdf.inputs:
        bsdf.inputs['Emission Color'].default_value = (r, g, b, 1.0)
        bsdf.inputs['Emission Strength'].default_value = emit
    mats[role] = m


# Real PBR materials kept separate in the GLB even when the game bin uses compat role 3.
SEM_SPECS = {
    'paint_zandvoort_blue': (0.13, 0.39, 0.64, 0.30, 0.13, 1.0, 0.0),
    'glass_tinted': (0.02, 0.03, 0.04, 0.05, 0.06, 1.0, 0.0),
    'carbon_fibre': (0.018, 0.019, 0.021, 0.35, 0.28, 0.85, 0.0),
    'gloss_black': (0.012, 0.013, 0.014, 0.08, 0.12, 0.9, 0.0),
    'dark_metal_barrel': (0.10, 0.11, 0.12, 0.88, 0.30, 0.15, 0.0),
    'rubber': (0.016, 0.017, 0.019, 0.00, 0.74, 0.0, 0.0),
    'liner_rubber': (0.018, 0.019, 0.020, 0.02, 0.65, 0.0, 0.0),
    'polished_aluminium': (0.76, 0.79, 0.82, 0.94, 0.14, 0.3, 0.0),
    'cast_alloy': (0.56, 0.59, 0.62, 0.82, 0.24, 0.2, 0.0),
    'caliper_blue': (0.05, 0.18, 0.58, 0.65, 0.22, 0.9, 0.0),
    'led_white': (0.95, 0.98, 1.00, 0.00, 0.10, 0.5, 4.5),
    'led_red': (0.85, 0.04, 0.04, 0.05, 0.16, 0.8, 3.2),
    'led_amber': (0.95, 0.34, 0.02, 0.05, 0.18, 0.6, 2.2),
    'lamp_housing': (0.010, 0.012, 0.015, 0.10, 0.38, 0.0, 0.0),
    'smoked_lamp_glass': (0.04, 0.06, 0.08, 0.08, 0.06, 1.0, 0.0),
    'grille_core': (0.018, 0.020, 0.022, 0.08, 0.55, 0.0, 0.0),
    'underbody': (0.020, 0.022, 0.024, 0.15, 0.48, 0.0, 0.0),
    'plate_frame': (0.022, 0.025, 0.030, 0.20, 0.35, 0.0, 0.0),
    'plate': (0.82, 0.84, 0.86, 0.05, 0.40, 0.0, 0.0),
}

def semantic_material(q):
    role = int(q['role'])
    name = q['name'].lower()
    cat = q.get('category', '')
    if role == 1:
        return 'paint_zandvoort_blue'
    if role == 2:
        return 'glass_tinted'
    if role == 3:
        if 'carbon' in name or 'spoiler' in name or 'roof' in name:
            return 'carbon_fibre'
        if cat in ('wheel', 'hub', 'rotor', 'knuckle', 'suspension', 'chassis') or 'barrel' in name or 'hub' in name:
            return 'dark_metal_barrel'
        return 'gloss_black'
    return {
        5: 'liner_rubber', 6: 'polished_aluminium', 7: 'cast_alloy', 8: 'led_white',
        9: 'led_red', 10: 'rubber', 11: 'caliper_blue', 13: 'led_amber',
        14: 'lamp_housing', 15: 'smoked_lamp_glass', 16: 'grille_core',
        19: 'underbody', 27: 'plate_frame', 28: 'plate',
    }.get(role, 'gloss_black')

def make_mat(name, spec):
    r, g, b, met, rough, coat, emit = spec
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (r, g, b, 1.0)
    bsdf.inputs['Metallic'].default_value = met
    bsdf.inputs['Roughness'].default_value = rough
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = coat
        bsdf.inputs['Coat Roughness'].default_value = 0.05
    if emit > 0 and 'Emission Strength' in bsdf.inputs:
        bsdf.inputs['Emission Color'].default_value = (r, g, b, 1.0)
        bsdf.inputs['Emission Strength'].default_value = emit
    return m

sem_mats = {name: make_mat(name, spec) for name, spec in SEM_SPECS.items()}

# Build objects with parent empties for groups 0..8
parents = {}
for g in range(9):
    emp = bpy.data.objects.new(f'group_{g}', None)
    scene.collection.objects.link(emp)
    parents[g] = emp

for idx, q in enumerate(parts):
    V = np.array(q['vertices'], float)
    F = np.array(q['faces'], int)
    piv = np.array(q.get('pivot', [0, 0, 0]), float)
    g = int(q['group'])
    if g > 0 and parents[g].location.length == 0 and np.linalg.norm(piv) > 0:
        parents[g].location = tuple(piv)
    local_V = V - piv if g > 0 else V
    mesh = bpy.data.meshes.new(f"{idx:03d}_{q['name']}")
    mesh.from_pydata(local_V.tolist(), [], F.tolist())
    if q.get('uv'):
        uv_layer = mesh.uv_layers.new(name='UVMap')
        uv_arr = q['uv']
        for poly in mesh.polygons:
            for li in poly.loop_indices:
                vi = mesh.loops[li].vertex_index
                uv_layer.data[li].uv = uv_arr[vi]
    if q.get('smooth', True):
        mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
        # Apply exact game-engine corner_normals (dot > 0.68 ~ 47 deg) so crisp edges stay razor-sharp!
        T = local_V[F]
        C = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        U = C / np.maximum(np.linalg.norm(C, axis=1, keepdims=True), 1e-12)
        inc = [[] for _ in range(len(local_V))]
        for fj, tri in enumerate(F):
            for vi in tri:
                inc[int(vi)].append(fj)
        cn = []
        for fj, tri in enumerate(F):
            nf = U[fj]
            for vi in tri:
                adj = np.array(inc[int(vi)])
                good = (U[adj] @ nf) > 0.68
                vn = C[adj[good]].sum(0)
                vn /= max(1e-12, np.linalg.norm(vn))
                cn.append(vn.tolist())
        mesh.normals_split_custom_set(cn)
    mesh.update()
    obj = bpy.data.objects.new(q['name'], mesh)
    obj['role'] = int(q['role'])
    obj['group'] = g
    obj['category'] = q['category']
    obj.parent = parents[g]
    mat_name = semantic_material(q)
    mesh.materials.append(sem_mats[mat_name])
    obj['pbr_material'] = mat_name
    scene.collection.objects.link(obj)

if do_export:
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / f'{prefix}.blend'))
    bpy.ops.export_scene.gltf(filepath=str(out_dir / f'{prefix}.glb'), export_format='GLB', export_yup=True)
    used = {}
    for q in parts:
        used.setdefault(semantic_material(q), {'role_compat': set(), 'parts': []})
        used[semantic_material(q)]['role_compat'].add(int(q['role']))
        used[semantic_material(q)]['parts'].append(q['name'])
    listing = []
    for name, spec in SEM_SPECS.items():
        if name not in used:
            continue
        listing.append({
            'material': name,
            'baseColor': list(spec[:3]),
            'metallic': spec[3],
            'roughness': spec[4],
            'clearcoat': spec[5],
            'game_roles': sorted(used[name]['role_compat']),
            'part_count': len(used[name]['parts']),
            'parts': used[name]['parts'],
        })
    (out_dir / f'{prefix}_materials.json').write_text(__import__('json').dumps(listing, indent=2), encoding='utf8')
    print(f'Wrote {prefix}_materials.json', flush=True)
    print(f'Exported {prefix}.blend and {prefix}.glb', flush=True)

# Studio lighting & floor (only for render, not saved in .blend/.glb!)
bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, -0.002))
floor = bpy.context.object
fm = bpy.data.materials.new('studio_floor')
fm.use_nodes = True
fb = fm.node_tree.nodes['Principled BSDF']
fb.inputs['Base Color'].default_value = (0.14, 0.15, 0.17, 1.0)
fb.inputs['Roughness'].default_value = 0.28
floor.data.materials.append(fm)

world = bpy.data.worlds.new('studio_world')
scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.28, 0.31, 0.36, 1.0)
world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.45

def add_light(name, loc, aim, power, sx, sy):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.shape = 'RECTANGLE'; ld.size = sx; ld.size_y = sy; ld.energy = power
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = loc
    lo.rotation_euler = (Vector(aim) - lo.location).to_track_quat('-Z', 'Y').to_euler()

add_light('softbox_top',   (0.0, -0.4, 5.2), (0, 0, 0.5), 1450, 7.0, 2.2)
add_light('key_front_r',   (4.5, -5.2, 2.6), (0, -0.3, 0.55), 1050, 4.5, 1.8)
add_light('fill_left',     (-5.0, -1.0, 2.2), (0, 0, 0.55), 850, 5.0, 2.0)
add_light('rim_rear',      (-2.0, 5.8, 2.8), (0, 0.5, 0.6), 1200, 5.5, 1.8)

scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 16
scene.cycles.use_denoising = True
scene.render.threads_mode = 'FIXED'
scene.render.threads = 6
scene.render.resolution_x = 960
scene.render.resolution_y = 580
scene.view_settings.view_transform = 'AgX'

cam_d = bpy.data.cameras.new('cam')
cam = bpy.data.objects.new('cam', cam_d)
scene.collection.objects.link(cam)
scene.camera = cam

VIEWS = {
    'front34':    ('PERSP', 58, (4.3, -5.4, 1.65), (0.0, -0.15, 0.56), 5.6),
    'rear34':     ('PERSP', 58, (-4.3, 5.6, 1.75), (0.0,  0.15, 0.58), 5.6),
    'side':       ('ORTHO', 50, (7.5,  0.0, 0.85), (0.0,  0.05, 0.60), 5.4),
    'close_nose': ('PERSP', 65, (1.65, -3.75, 0.88), (0.05, -2.05, 0.52), 2.5),
    'close_arch': ('PERSP', 65, (2.65, -2.35, 0.78), (0.85, -1.35, 0.44), 1.6),
    'close_rim':  ('PERSP', 70, (2.05, -1.78, 0.42), (0.8085, -1.3735, 0.33755), 0.9),
    'interior':   ('PERSP', 22, (0.0, 1.15, 1.12), (0.0, -0.45, 0.82), 3.0),
    'close_tail': ('PERSP', 65, (-1.85, 3.85, 0.95), (-0.05, 2.15, 0.58), 2.5),
}

for vname in req_views:
    ctype, lens, loc, aim, oscale = VIEWS[vname]
    cam_d.type = ctype
    cam_d.lens = lens
    cam_d.ortho_scale = oscale
    cam.location = loc
    cam.rotation_euler = (Vector(aim) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = str(out_dir / f'{prefix}_{vname}.png')
    bpy.ops.render.render(write_still=True)
    print(f'Rendered {prefix}_{vname}.png', flush=True)
