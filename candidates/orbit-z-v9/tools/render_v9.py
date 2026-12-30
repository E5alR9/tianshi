import bpy, sys, math, os
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
src, prefix = args[0], args[1]
mode = args[2] if len(args) > 2 else 'all'
samples = int(args[3]) if len(args) > 3 else 24

bpy.ops.wm.open_mainfile(filepath=src)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = samples
scene.cycles.use_denoising = True
scene.render.resolution_x = 1280
scene.render.resolution_y = 800

world = bpy.data.worlds.new('w')
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs[0].default_value = (0.55, 0.6, 0.68, 1)
bg.inputs[1].default_value = 0.9

bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, -0.002))
g = bpy.context.object
gm = bpy.data.materials.new('ground'); gm.use_nodes = True
gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.18, 0.18, 0.19, 1)
gm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.35
g.data.materials.append(gm)

def area(name, loc, size, power):
    l = bpy.data.lights.new(name, 'AREA')
    l.shape = 'RECTANGLE'; l.size = size; l.size_y = size * 0.4; l.energy = power
    o = bpy.data.objects.new(name, l); scene.collection.objects.link(o); o.location = loc
    d = Vector((0, 0, 0.5)) - o.location
    o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()

area('top', (0, 0, 6), 8, 2500)
area('left', (-5, -2, 3), 6, 1800)
area('right', (5, 3, 3), 6, 1800)
area('front', (0, -6, 2.5), 6, 1200)

cam_data = bpy.data.cameras.new('cam')
cam = bpy.data.objects.new('cam', cam_data)
scene.collection.objects.link(cam); scene.camera = cam

if mode in ('main', 'all', 'key'):
    cam_data.lens = 60
    target = Vector((0, 0, 0.55))
    views = {
        'front34': ((6.2, -6.6, 2.6), None),
        'rear34': ((-6.0, 6.8, 2.6), None),
        'side': ((8.5, 0.0, 1.1), None),
    }
    if mode in ('main', 'all'):
        views.update({
            'top': ((0.01, -0.01, 9.5), None),
            'front': ((0.0, -8.5, 1.3), None),
            'rear': ((0.0, 8.5, 1.3), None),
        })
    for name, (c, t) in views.items():
        cam.location = c
        d = target - cam.location
        cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        if name == 'top':
            cam.rotation_euler = (0, 0, 0)
        cam_data.type = 'ORTHO' if name in ('side', 'top', 'front', 'rear') else 'PERSP'
        cam_data.ortho_scale = 5.8
        scene.render.filepath = f'{prefix}_{name}.png'
        bpy.ops.render.render(write_still=True)

if mode in ('close', 'all', 'key'):
    cam_data.type = 'PERSP'
    cam_data.lens = 70
    scene.render.resolution_x = 1100
    views = {
        'close_nose': ((1.6, -4.2, 1.1), (0, -2.1, 0.4)),
        'close_arch_front': ((3.0, -2.6, 0.9), (1.0, -1.45, 0.45)),
        'close_tail': ((-1.8, 4.2, 1.3), (0, 2.1, 0.5)),
        'close_door': ((3.6, 0.2, 1.2), (0.9, 0.0, 0.6)),
    }
    if mode in ('close', 'all'):
        views['close_arch_rear'] = ((3.0, 2.6, 0.9), (1.0, 1.45, 0.45))
    for name, (c, t) in views.items():
        cam.location = c
        d = Vector(t) - cam.location
        cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = f'{prefix}_{name}.png'
        bpy.ops.render.render(write_still=True)
