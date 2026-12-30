"""Render v3 vs v4 same-camera, same-light comparison views using lightweight Workbench studio.
Outputs 2-way (v3 | v4) images into v4/images/ (for public repo) and optionally 3-way with
factory ref into private-handoff/bmw-i8-coupe/v4/ref_compare/ (never in public repo).

Usage:
  blender -b --disable-autoexec --factory-startup -t 4 --python-exit-code 1     --python render_compare_v5.py -- <v3_glb_dir> <v4_glb_dir> <out_images_dir>
"""
import bpy, sys, subprocess
from pathlib import Path
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
V4_DIR = Path(args[0]).resolve()
V5_DIR = Path(args[1]).resolve()
OUT_IMG = Path(args[2]).resolve()
OUT_IMG.mkdir(parents=True, exist_ok=True)
RAW = Path('/tmp/i8v5_render')
RAW.mkdir(parents=True, exist_ok=True)

# 5 required near views + 1 far view (engine coords: +X left, -Y front, +Z up)
VIEWS = [
    ('34_front',    'near', 'PERSP', (3.65, -4.35, 1.48), (0.0, -0.15, 0.56), 45.0, None),
    ('side',        'near', 'ORTHO', (7.00,  0.00, 0.65), (0.0,  0.00, 0.65), None, 5.25),
    ('34_rear',     'near', 'PERSP', (-3.55, 4.45, 1.42), (0.0,  0.25, 0.58), 45.0, None),
    ('front',       'near', 'ORTHO', (0.00, -6.50, 0.62), (0.0,  0.00, 0.62), None, 2.55),
    ('rear',        'near', 'ORTHO', (0.00,  6.50, 0.64), (0.0,  0.00, 0.64), None, 2.55),
    ('far_34_rear', 'far',  'PERSP', (-3.75, 4.35, 1.42), (0.0,  0.25, 0.58), 45.0, None),
]

def setup_scene():
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.display.shading.light = 'STUDIO'
    sc.display.shading.studio_light = 'studio.sl'
    sc.display.shading.color_type = 'MATERIAL'
    sc.display.shading.show_specular_highlight = True
    sc.display.shading.show_cavity = True
    sc.display.shading.cavity_type = 'WORLD'
    sc.display.shading.show_shadows = True
    sc.render.resolution_x = 960
    sc.render.resolution_y = 540
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.world = bpy.data.worlds.new('W')
    sc.world.use_nodes = False
    sc.world.color = (0.86, 0.87, 0.89)
    # Ground plane
    bpy.ops.mesh.primitive_plane_add(size=30.0, location=(0.0, 0.0, -0.002))
    gp = bpy.context.active_object
    gm = bpy.data.materials.new('Ground')
    gm.diffuse_color = (0.55, 0.56, 0.58, 1.0)
    gp.data.materials.append(gm)

def render_glb(glb_path, tag, lod_filter):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    setup_scene()
    sc = bpy.context.scene
    cam_data = bpy.data.cameras.new('Cam')
    cam_ob = bpy.data.objects.new('Cam', cam_data)
    sc.collection.objects.link(cam_ob)
    sc.camera = cam_ob

    for vname, lod, ctype, loc, tgt, lens, oscale in VIEWS:
        if lod != lod_filter:
            continue
        cam_data.type = ctype
        if ctype == 'PERSP':
            cam_data.lens = lens
        else:
            cam_data.ortho_scale = oscale
        cam_ob.location = Vector(loc)
        direction = Vector(tgt) - cam_ob.location
        cam_ob.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        out_p = RAW / f'{tag}_{vname}.png'
        sc.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)

for lod in ('near', 'far'):
    render_glb(V4_DIR / f'BMW-i8-v4-{lod}.glb', 'v4', lod)
    render_glb(V5_DIR / f'BMW-i8-v5-{lod}.glb', 'v5', lod)

# Stitch v3 (left) | v4 (right) with ffmpeg
for vname, _, _, _, _, _, _ in VIEWS:
    p3 = RAW / f'v4_{vname}.png'
    p4 = RAW / f'v5_{vname}.png'
    dst = OUT_IMG / f'v5_compare_{vname}.png'
    cmd = [
        'ffmpeg', '-y', '-loglevel', 'error',
        '-i', str(p3), '-i', str(p4),
        '-filter_complex',
        "[0:v]drawtext=text='v4':x=18:y=16:fontsize=30:fontcolor=black:box=1:boxcolor=white@0.65:boxborderw=6[l];"
        "[1:v]drawtext=text='v5':x=18:y=16:fontsize=30:fontcolor=black:box=1:boxcolor=white@0.65:boxborderw=6[r];"
        "[l][r]hstack=inputs=2",
        str(dst),
    ]
    subprocess.run(cmd, check=True)
    print('[render_compare_v5] wrote', dst.name, flush=True)
