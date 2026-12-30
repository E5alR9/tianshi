"""Lightweight Blender Workbench renders for BMW i8 Coupe (2014) v2.
Renders 4 views at 960x540 (low CPU cost, no GPU needed):
  - v2_34_front.png   : 3/4 front-left exterior
  - v2_34_rear.png    : 3/4 rear-right exterior
  - v2_side_profile.png : orthographic left side profile
  - v2_wheel_closeup.png: front-left wheel + U-caliper + disc closeup (tyre semi-hidden or cutaway angle)
Usage:
  blender -b --disable-autoexec --factory-startup -t 4 --python-exit-code 1 \
    --python render_v2.py -- <near.glb> <images_dir>
"""
import math, sys
from pathlib import Path
import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
GLB = Path(args[0]).resolve()
OUT = Path(args[1]).resolve()
OUT.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(GLB))

scene = bpy.context.scene
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'STUDIO'
scene.display.shading.studio_light = 'studio.sl'
scene.display.shading.color_type = 'MATERIAL'
scene.display.shading.show_cavity = True
scene.display.shading.show_shadows = True
scene.display.shading.shadow_intensity = 0.35
scene.render.resolution_x = 960
scene.render.resolution_y = 540
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.world = bpy.data.worlds.new('W')
scene.world.color = (0.93, 0.94, 0.96)

# Add subtle ground plane
bpy.ops.mesh.primitive_plane_add(size=18.0, location=(0, 0, -0.002))
gnd = bpy.context.active_object
gmat = bpy.data.materials.new('Ground')
gmat.diffuse_color = (0.85, 0.87, 0.90, 1.0)
gnd.data.materials.append(gmat)

cam_data = bpy.data.cameras.new('Cam')
cam_obj = bpy.data.objects.new('Cam', cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj

def aim(loc, target, lens=45.0, ortho=False, ortho_scale=5.4):
    cam_obj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    if ortho:
        cam_data.type = 'ORTHO'
        cam_data.ortho_scale = ortho_scale
    else:
        cam_data.type = 'PERSP'
        cam_data.lens = lens

# Engine axes in GLB: +X driver left, -Y forward, +Z up
# 1. 3/4 Front-Left
aim((3.7, -4.4, 1.55), (0.0, -0.1, 0.58), lens=45.0)
scene.render.filepath = str(OUT / 'v2_34_front.png')
bpy.ops.render.render(write_still=True)

# 2. 3/4 Rear-Right
aim((-3.7, 4.4, 1.55), (0.0, 0.1, 0.60), lens=45.0)
scene.render.filepath = str(OUT / 'v2_34_rear.png')
bpy.ops.render.render(write_still=True)

# 3. Side profile (left side, +X looking toward -X)
aim((7.0, 0.0, 0.65), (0.0, 0.0, 0.65), ortho=True, ortho_scale=5.3)
scene.render.filepath = str(OUT / 'v2_side_profile.png')
bpy.ops.render.render(write_still=True)

# 4. Front-left wheel / caliper / disc closeup (hide outer FL tyre briefly to expose rim+caliper+disc clearly!)
# Keep rim & caliper & disc visible; hide only FL tyre so the U-caliper straddling the disc is crystal clear
hidden = []
for ob in bpy.data.objects:
    if ob.type == 'MESH' and ('FL' in ob.name) and any('Tyre' in (m.name if m else '') for m in ob.data.materials):
        ob.hide_render = True
        hidden.append(ob)
aim((1.85, -1.95, 0.50), (0.80, -1.40, 0.36), lens=55.0)
scene.render.filepath = str(OUT / 'v2_wheel_closeup.png')
bpy.ops.render.render(write_still=True)
for ob in hidden:
    ob.hide_render = False

print("[render_v2] rendered 4 views to", OUT, flush=True)
