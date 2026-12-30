"""Render Stage-2 M8 F92 with identical camera/lighting to source/extracted/render.py (before/after comparison)
plus orthographic 4-view renders for blueprint overlay (ground line z=0, wheelbase 2.827 m).
CPU background, low-res, 2 threads.
"""
import bpy
import sys
from mathutils import Vector
from pathlib import Path

OUT = Path(__file__).resolve().parent / 'renders'
OUT.mkdir(parents=True, exist_ok=True)

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 8
scene.cycles.use_denoising = True
scene.render.resolution_x = 850
scene.render.resolution_y = 540
scene.render.resolution_percentage = 100
scene.render.threads_mode = 'FIXED'
scene.render.threads = 2
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = -0.12

world = bpy.data.worlds.new('Neutral studio world')
scene.world = world
world.use_nodes = True
world.node_tree.nodes.get('Background').inputs[0].default_value = (0.20, 0.23, 0.30, 1)
world.node_tree.nodes.get('Background').inputs[1].default_value = 0.48


def aim(o, p):
    o.rotation_euler = (Vector(p) - o.location).to_track_quat('-Z', 'Y').to_euler()


def area(name, pos, target, power, shape, size, size_y=None, color=(1, 1, 1)):
    d = bpy.data.lights.new(name, 'AREA')
    d.energy = power
    d.shape = shape
    d.size = size
    if size_y:
        d.size_y = size_y
    d.color = color
    o = bpy.data.objects.new(name, d)
    scene.collection.objects.link(o)
    o.location = pos
    aim(o, target)


area('Key strip', (-3, -2, 4), (0, 0, 0.4), 850, 'RECTANGLE', 4.8, 1.15, (1, 0.93, 0.83))
area('Cool fill', (3, 1, 3), (0, 0, 0.35), 650, 'RECTANGLE', 4.5, 1.2, (0.77, 0.87, 1))
area('Overhead', (0, 0, 5), (0, 0, 0), 550, 'RECTANGLE', 6, 0.8)
area('Rear rim', (0, 4, 2.5), (0, 0, 0.7), 650, 'RECTANGLE', 4, 0.9)

bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -0.023))
floor = bpy.context.object
floor.name = 'Studio floor'
mf = bpy.data.materials.new('Floor')
mf.use_nodes = True
mf.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = (0.06, 0.073, 0.09, 1)
mf.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value = 0.32
floor.data.materials.append(mf)

c = bpy.data.cameras.new('Preview camera')
cam = bpy.data.objects.new('Preview camera', c)
scene.collection.objects.link(cam)
scene.camera = cam
c.lens = 48

# Exact same 4 camera views as source/extracted/render.py!
views = {
    'front': (4.75, -6.8, 2.73),
    'rear': (4.95, 6.7, 2.8),
    'side': (8.0, 0, 1.8),
    'top': (2.5, -3.1, 10.0),
}
for name, loc in views.items():
    cam.location = loc
    aim(cam, (0, 0, 0.70))
    scene.render.filepath = str(OUT / f'stage2_{name}.png')
    bpy.ops.render.render(write_still=True)

# Orthographic 4 views (transparent background, fast 4 samples) for blueprint overlay
floor.hide_render = True
scene.render.film_transparent = True
scene.cycles.samples = 4
c.type = 'ORTHO'
c.sensor_fit = 'HORIZONTAL'

# Side view: nose left (-Y), tail right (+Y), ground at z=0. Blueprint side span 800 px = 4.867 m.
# Use 900x360 with ortho_scale = 5.475375 m -> 4.867 m = 800 px exactly!
ortho_specs = [
    ('ortho_side', (10.0, 0.0, 0.681), (0.0, 0.0, 0.681), 5.475375, 900, 360),
    ('ortho_top', (0.0, 0.0, 10.0), (0.0, 0.0, 0.0), 5.475375, 900, 420),
    ('ortho_front', (0.0, -10.0, 0.681), (0.0, 0.0, 0.681), 2.7376875, 450, 360),
    ('ortho_rear', (0.0, 10.0, 0.681), (0.0, 0.0, 0.681), 2.7376875, 450, 360),
]
for name, loc, tgt, scale, rx, ry in ortho_specs:
    scene.render.resolution_x = rx
    scene.render.resolution_y = ry
    c.ortho_scale = scale
    cam.location = loc
    if name == 'ortho_top':
        # Nose left (-Y -> -X image), +X up -> rotation_euler = (0, 0, pi/2)
        cam.rotation_euler = (0.0, 0.0, -1.57079632679)
    else:
        aim(cam, tgt)
    scene.render.filepath = str(OUT / f'{name}.png')
    bpy.ops.render.render(write_still=True)

print('RENDER_STAGE2_OK')
