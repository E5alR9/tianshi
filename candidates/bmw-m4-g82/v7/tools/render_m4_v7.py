"""Low-sample identical-camera comparisons: left v6, right v7.
6 views: interior_driver, interior_passenger, tail, air_curtain_arch, wheel, rear_34.
Usage: nice -n 19 blender -b -t 2 --python render_m4_v7.py -- stock|widebody|all [view1,view2]
"""
import bpy, sys, struct, zlib, json
from pathlib import Path
from mathutils import Vector
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['all']
requested = argv[0]
ONLY_VIEWS = set(argv[1].split(',')) if len(argv) > 1 else None
assert requested in ('stock', 'widebody', 'all')
HERE = Path(__file__).resolve().parent
PRIVATE = Path('/workspace/tianshi/private-handoff/bmw-m4-g82/v7')

VIEWS = [
    # Passenger side (-X) looking toward +X driver cockpit: shows driver door card (no body paint!), M wheel, square shifter, carbon bucket seat
    ('interior_passenger', (-0.34,  0.14, 0.96), ( 0.28, -0.26, 0.80), 21),
    # Driver side (+X) looking across toward -X passenger side & center console: shows square M Steptronic shifter, carbon seat shell/cushions, passenger door card
    ('interior_driver',    ( 0.26,  0.56, 1.02), (-0.18, -0.18, 0.78), 22),
    ('tail',               (-0.92,  4.48, 0.96), (-0.34,  2.35, 0.72), 68),
    ('air_curtain_arch',   (-1.90, -3.55, 0.56), (-0.82, -2.05, 0.38), 58),
    ('wheel',              (-2.15, -1.54, 0.40), (-0.86, -1.54, 0.35), 62),
    ('rear_34',            (-3.45,  4.65, 1.52), ( 0.00,  0.05, 0.58), 42),
]

def render_blend(blend_path: Path, prefix: str, renders_dir: Path):
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 3
    sc.cycles.use_denoising = True
    sc.render.threads_mode = 'FIXED'
    sc.render.threads = 2
    sc.render.resolution_x = 720
    sc.render.resolution_y = 459
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.exposure = 0.25

    w = bpy.data.worlds.new('StudioWorld')
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (0.14, 0.16, 0.19, 1.0)
    bg.inputs['Strength'].default_value = 0.85

    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -0.001))
    fl = bpy.context.active_object
    fm = bpy.data.materials.new('Floor')
    fm.use_nodes = True
    bsdf = fm.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (0.10, 0.11, 0.13, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.35
    fl.data.materials.append(fm)

    for name, loc, rot, energy, sz in [
        ('Key',   (-4.2, -4.5, 4.8), (0.82, 0.0, -0.75), 900, 4.0),
        ('Fill',  ( 5.0, -2.0, 3.6), (1.00, 0.0,  1.20), 420, 4.5),
        ('Rim',   ( 1.5,  5.2, 3.8), (1.05, 0.0,  2.85), 550, 3.5),
    ]:
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy; ld.size = sz
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc; lo.rotation_euler = rot

    cab_ld = bpy.data.lights.new('CabinFill', type='POINT')
    cab_ld.energy = 0.0
    cab_ld.shadow_soft_size = 0.22
    cab_lo = bpy.data.objects.new('CabinFill', cab_ld)
    bpy.context.collection.objects.link(cab_lo)
    cab_lo.location = (0.0, 0.08, 1.16)

    cab_ld2 = bpy.data.lights.new('CabinFillRear', type='POINT')
    cab_ld2.energy = 0.0
    cab_ld2.shadow_soft_size = 0.20
    cab_lo2 = bpy.data.objects.new('CabinFillRear', cab_ld2)
    bpy.context.collection.objects.link(cab_lo2)
    cab_lo2.location = (0.0, 0.55, 1.10)

    cd = bpy.data.cameras.new('Cam')
    co = bpy.data.objects.new('Cam', cd)
    bpy.context.collection.objects.link(co)
    sc.camera = co

    out_paths = {}
    for vname, loc, tgt, lens in VIEWS:
        if ONLY_VIEWS and vname not in ONLY_VIEWS:
            continue
        is_int = vname.startswith('interior')
        cab_ld.energy = 32.0 if is_int else 0.0
        cab_ld2.energy = 18.0 if is_int else 0.0
        co.location = loc
        cd.lens = lens
        cd.clip_start = 0.02 if is_int else 0.1
        d = Vector(tgt) - Vector(loc)
        co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        outp = renders_dir / f'{prefix}_{vname}.png'
        sc.render.filepath = str(outp)
        bpy.ops.render.render(write_still=True)
        out_paths[vname] = outp
    return out_paths

def write_png_rgba(path: Path, arr_u8):
    h, w, _ = arr_u8.shape
    raw = b''.join(b'\x00' + arr_u8[y].tobytes() for y in range(h))
    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    ihdr = struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b'')
    path.write_bytes(png)

def load_rgba_u8(path: Path):
    img = bpy.data.images.load(str(path))
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    bpy.data.images.remove(img)
    return np.clip(np.rint(px[::-1] * 255.0), 0, 255).astype(np.uint8)

for variant in (['stock', 'widebody'] if requested == 'all' else [requested]):
    BEFORE_BLEND = Path('/workspace/tianshi/private-handoff/bmw-m4-g82/v6') / variant / 'G82-v6.blend'
    AFTER_BLEND = PRIVATE / variant / 'G82-v7.blend'
    RENDERS = HERE.parent / variant / 'renders'
    RENDERS.mkdir(parents=True, exist_ok=True)
    b_paths = render_blend(BEFORE_BLEND, 'v6', RENDERS)
    a_paths = render_blend(AFTER_BLEND, 'v7', RENDERS)
    for vname, *_ in VIEWS:
        if ONLY_VIEWS and vname not in ONLY_VIEWS:
            continue
        left = load_rgba_u8(b_paths[vname]); right = load_rgba_u8(a_paths[vname])
        sep = np.full((left.shape[0], 4, 4), 255, dtype=np.uint8)
        write_png_rgba(RENDERS / f'compare_{vname}.png', np.concatenate([left, sep, right], axis=1))
        b_paths[vname].unlink(missing_ok=True); a_paths[vname].unlink(missing_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(PRIVATE / variant / 'G82-v7.glb'))
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    check = {
        'blendOpenedAndRendered': True,
        'glbImported': bool(meshes),
        'glbMeshObjects': len(meshes),
        'glbRegistrationPresent': any(o.name.startswith('Registration') for o in meshes),
    }
    data = HERE.parent / variant / 'data'; data.mkdir(parents=True, exist_ok=True)
    (data / 'file_open_check.json').write_text(json.dumps(check, indent=2) + '\n')
    print('RENDER_V7_COMPARE_DONE', variant, check)
