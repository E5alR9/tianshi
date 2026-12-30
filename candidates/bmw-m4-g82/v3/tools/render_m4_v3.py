"""Render identical-camera, identical-lighting Before (v2) vs After (v3) comparison views.
Full-car non-clipping side & top framing (800x510 Cycles CPU, 7 samples + OpenImageDenoise).
Usage: blender -b -t 4 --python render_m4_v3.py -- stock|widebody
"""
import bpy, sys, struct, zlib
from pathlib import Path
from mathutils import Vector
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['stock']
variant = argv[0]
assert variant in ('stock', 'widebody')

HERE = Path(__file__).resolve().parent
V3_DIR = HERE.parent / variant
V2_DIR = HERE.parent.parent / 'v2' / variant
RENDERS = V3_DIR / 'renders'
RENDERS.mkdir(parents=True, exist_ok=True)

BEFORE_BLEND = V2_DIR / 'G82-v2.blend'
AFTER_BLEND = V3_DIR / 'G82-v3.blend'

# Non-clipping full-car framing for all 4 views (side & top pulled back cleanly!)
VIEWS = [
    ('front', (-3.45, -4.65, 1.52), (0.0, -0.05, 0.58), 42),
    ('rear',  ( 3.45,  4.65, 1.52), (0.0,  0.05, 0.58), 42),
    ('side',  (-6.90,  0.00, 1.05), (0.0,  0.00, 0.62), 38),
    ('top',   ( 0.00, -0.05, 8.20), (0.0,  0.00, 0.40), 38),
]

def render_blend(blend_path: Path, prefix: str):
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 7
    sc.cycles.use_denoising = True
    sc.render.threads_mode = 'FIXED'
    sc.render.threads = 4
    sc.render.resolution_x = 800
    sc.render.resolution_y = 510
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
        ('Key',  (-4.2, -4.5, 4.8), (0.82, 0.0, -0.75), 900, 4.0),
        ('Fill', ( 5.0, -2.0, 3.6), (1.00, 0.0,  1.20), 420, 4.5),
        ('Rim',  ( 1.5,  5.2, 3.8), (1.05, 0.0,  2.85), 550, 3.5),
    ]:
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy; ld.size = sz
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc; lo.rotation_euler = rot

    cd = bpy.data.cameras.new('Cam')
    co = bpy.data.objects.new('Cam', cd)
    bpy.context.collection.objects.link(co)
    sc.camera = co

    out_paths = {}
    for vname, loc, tgt, lens in VIEWS:
        co.location = loc
        cd.lens = lens
        d = Vector(tgt) - Vector(loc)
        co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        outp = RENDERS / f'{prefix}_{vname}.png'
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

b_paths = render_blend(BEFORE_BLEND, 'v2')
a_paths = render_blend(AFTER_BLEND, 'v3')

for vname, _, _, _ in VIEWS:
    left = load_rgba_u8(b_paths[vname])
    right = load_rgba_u8(a_paths[vname])
    h = left.shape[0]
    sep = np.full((h, 4, 4), 255, dtype=np.uint8)
    comb = np.concatenate([left, sep, right], axis=1)
    write_png_rgba(RENDERS / f'compare_{vname}.png', comb)
    b_paths[vname].unlink(missing_ok=True)
    a_paths[vname].unlink(missing_ok=True)

print(f'RENDER_V3_COMPARE_DONE {variant}')
