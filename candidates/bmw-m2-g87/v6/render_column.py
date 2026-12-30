"""Driver-eye view of the steering column area, v5 vs v6 near, same camera and light.
Usage: blender -b --python render_column.py -- <parts.json> <out.png>
"""
import bpy, json, sys
from pathlib import Path
from mathutils import Vector
args = sys.argv[sys.argv.index('--') + 1:]
parts = json.loads(Path(args[0]).read_text()); out = args[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
cols = {3: (0.03, 0.03, 0.035, 1), 5: (0.25, 0.08, 0.06, 1), 7: (0.5, 0.5, 0.52, 1), 14: (0.02, 0.02, 0.02, 1), 15: (0.05, 0.1, 0.2, 1)}
for o in parts:
    if o.get('category') != 'interior':
        continue
    me = bpy.data.meshes.new(o['name']); me.from_pydata(o['vertices'], [], o['faces']); me.update()
    ob = bpy.data.objects.new(o['name'], me); scene.collection.objects.link(ob)
    m = bpy.data.materials.new(o['name']); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.9, 0.45, 0.1, 1) if o['name'].startswith('Steering column') else cols.get(o['role'], (0.2, 0.2, 0.2, 1))
    me.materials.append(m)
world = bpy.data.worlds.new('w'); scene.world = world; world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.2
ld = bpy.data.lights.new('l', 'POINT'); ld.energy = 60
lo = bpy.data.objects.new('l', ld); scene.collection.objects.link(lo); lo.location = (0.34, 0.45, 1.15)
cam_d = bpy.data.cameras.new('c'); cam_d.lens = 30
cam = bpy.data.objects.new('c', cam_d); scene.collection.objects.link(cam); scene.camera = cam
cam.location = (0.95, -0.22, 0.62)
aim = Vector((0.34, -0.235, 0.885))
cam.rotation_euler = (aim - cam.location).to_track_quat('-Z', 'Y').to_euler()
scene.render.engine = 'CYCLES'; scene.cycles.samples = 24; scene.cycles.use_denoising = True
scene.render.threads_mode = 'FIXED'; scene.render.threads = 4
scene.render.resolution_x = 800; scene.render.resolution_y = 600
scene.render.filepath = out
bpy.ops.render.render(write_still=True)
