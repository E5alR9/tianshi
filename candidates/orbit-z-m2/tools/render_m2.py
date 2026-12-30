#!/usr/bin/env python3
import bpy, sys, os, math
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
M1_NEAR, M2_NEAR, M1_FAR, M2_FAR, OUT_DIR = args[0], args[1], args[2], args[3], args[4]
os.makedirs(OUT_DIR, exist_ok=True)

def render_blend(blend_path, prefix, is_near, skip_existing=False):
    bpy.ops.wm.open_mainfile(filepath=blend_path)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 20
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.transparent_max_bounces = 6
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0.25

    for o in list(bpy.data.objects):
        if o.type in ('LIGHT', 'CAMERA') or o.name.startswith('ground'):
            bpy.data.objects.remove(o, do_unlink=True)

    if not scene.world:
        scene.world = bpy.data.worlds.new('World')
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get('Background')
    if bg:
        bg.inputs[0].default_value = (0.28, 0.30, 0.34, 1.0)
        bg.inputs[1].default_value = 0.9

    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -0.002))
    g = bpy.context.object; g.name = 'ground'
    gm = bpy.data.materials.new('ground_mat'); gm.use_nodes = True
    bsdf = gm.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (0.18, 0.18, 0.19, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.35
    g.data.materials.append(gm)

    def area(name, loc, size, power, rot):
        l = bpy.data.lights.new(name, 'AREA')
        l.shape = 'RECTANGLE'; l.size = size; l.size_y = size * 0.4; l.energy = power
        o = bpy.data.objects.new(name, l); scene.collection.objects.link(o)
        o.location = loc; o.rotation_euler = rot

    area('top',   (0,  0, 6),   8, 2500, (0, 0, 0))
    area('left',  (-5,-2, 3),   6, 1800, (math.radians(60), 0, math.radians(-70)))
    area('right', (5,  3, 3),   6, 1800, (math.radians(60), 0, math.radians(120)))
    area('front', (0, -6, 2.5), 6, 1200, (math.radians(70), 0, 0))

    cam_data = bpy.data.cameras.new('cam')
    cam = bpy.data.objects.new('cam', cam_data)
    scene.collection.objects.link(cam); scene.camera = cam

    def shoot(name, loc, target, lens=60, ortho=False, res=(1100, 680)):
        out_p = os.path.join(OUT_DIR, f'{prefix}_{name}.png')
        if skip_existing and os.path.exists(out_p):
            return
        scene.render.resolution_x, scene.render.resolution_y = res
        cam.location = loc
        cam.rotation_euler = (Vector(target) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam_data.type = 'ORTHO' if ortho else 'PERSP'
        cam_data.lens = lens; cam_data.ortho_scale = 5.8
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)

    shoot('front34', (6.2, -6.6, 2.6), (0, 0, 0.55), lens=60)
    shoot('rear34',  (-6.0, 6.8, 2.6), (0, 0, 0.55), lens=60)
    shoot('side',    (8.5,  0.0, 1.1), (0, 0, 0.55), ortho=True)
    shoot('wheel_front', (2.6, -2.3, 0.75), (0.95, -1.446, 0.37), lens=70, res=(960, 680))
    if is_near:
        shoot('cabin_glass', (2.2, -2.4, 1.75), (0.0, -0.15, 0.72), lens=55, res=(960, 680))
        shoot('headlamp_plate', (1.1, -4.3, 0.65), (0.0, -2.30, 0.38), lens=75, res=(960, 680))
        shoot('taillamp_plate', (-1.1, 4.4, 0.85), (0.0, 2.35, 0.55), lens=75, res=(960, 680))
    else:
        shoot('wheel_front_left', (-2.6, -2.3, 0.75), (-0.95, -1.446, 0.37), lens=70, res=(960, 680))

render_blend(M1_NEAR, 'before_near', True,  skip_existing=False)
render_blend(M2_NEAR, 'after_near',  True,  skip_existing=False)
render_blend(M1_FAR,  'before_far',  False, skip_existing=False)
render_blend(M2_FAR,  'after_far',   False, skip_existing=False)
print("ALL BLENDER RENDERS DONE")
