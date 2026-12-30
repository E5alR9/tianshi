"""Low-sample identical-camera comparisons: left v4, right v5.
Usage: nice -n 19 blender -b -t 2 --python render_m4_v5.py -- stock|widebody|all
"""
import bpy, sys, struct, zlib, json
from pathlib import Path
from mathutils import Vector
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['all']
requested = argv[0]
assert requested in ('stock', 'widebody', 'all')
HERE = Path(__file__).resolve().parent
PRIVATE = Path('/workspace/tianshi/private-handoff/bmw-m4-g82/v5')

VIEWS = [
    ('rear',       (-3.45, 4.65, 1.52), (0., .05, .58), 42),
    ('air_curtain',(-1.85,-3.65,.78), (-.79,-2.10,.40), 62),
    ('badge',      (-1.05, 4.65, 1.12), (-.25,2.35,.73), 68),
]
WIDE_VIEW=('air_curtain_bottom',(-1.65,-3.35,.25),(-.83,-2.13,.31),78)

def render_blend(blend_path: Path, prefix: str):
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
    for vname, loc, tgt, lens in ACTIVE_VIEWS:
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

for variant in (['stock','widebody'] if requested=='all' else [requested]):
    BEFORE_BLEND = Path('/workspace/tianshi/private-handoff/bmw-m4-g82/v4')/variant/'G82-v4.blend'
    AFTER_BLEND = PRIVATE/variant/'G82-v5.blend'
    RENDERS = HERE.parent/variant/'renders'
    RENDERS.mkdir(parents=True,exist_ok=True)
    ACTIVE_VIEWS=VIEWS+([WIDE_VIEW] if variant=='widebody' else [])
    b_paths=render_blend(BEFORE_BLEND,'v4')
    a_paths=render_blend(AFTER_BLEND,'v5')
    for vname,*_ in ACTIVE_VIEWS:
        left=load_rgba_u8(b_paths[vname]); right=load_rgba_u8(a_paths[vname])
        sep=np.full((left.shape[0],4,4),255,dtype=np.uint8)
        write_png_rgba(RENDERS/f'compare_{vname}.png',np.concatenate([left,sep,right],axis=1))
        b_paths[vname].unlink(missing_ok=True); a_paths[vname].unlink(missing_ok=True)

    # Reopen the delivered GLB in this same Blender session to verify the export.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(PRIVATE/variant/'G82-v5.glb'))
    meshes=[o for o in bpy.data.objects if o.type=='MESH']
    check={'blendOpenedAndRendered':True,'glbImported':bool(meshes),'glbMeshObjects':len(meshes),
           'glbRegistrationPresent':any(o.name.startswith('Registration') for o in meshes)}
    data=HERE.parent/variant/'data'; data.mkdir(parents=True,exist_ok=True)
    (data/'file_open_check.json').write_text(json.dumps(check,indent=2)+'\n')
    print('RENDER_V5_COMPARE_DONE',variant,check)
