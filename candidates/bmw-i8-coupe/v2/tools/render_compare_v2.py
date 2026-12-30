"""Render v1 (rotated to engine axes) and v2 near GLB with IDENTICAL camera & studio light
to a raw output folder (stitched afterwards with system Python Pillow).
Usage:
  blender -b --disable-autoexec --factory-startup -t 4 --python-exit-code 1 \
    --python render_compare_v2.py -- <v1_editable.glb> <v2_near.glb> <raw_dir>
"""
import math, sys
from pathlib import Path
import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
V1_GLB = Path(args[0]).resolve()
V2_GLB = Path(args[1]).resolve()
RAW    = Path(args[2]).resolve()
RAW.mkdir(parents=True, exist_ok=True)

VIEWS = [
    ('34_front',      (3.7, -4.4, 1.55), (0.0, -0.1, 0.58), 45.0, False, 5.3, False),
    ('side',          (7.0,  0.0, 0.65), (0.0,  0.0, 0.65), 45.0, True,  5.3, False),
    ('wheel_closeup', (1.85, -1.95, 0.50), (0.80, -1.40, 0.36), 55.0, False, 5.3, True),
]

def render_glb(glb_path, rotate_z90, tag):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    if rotate_z90:
        root = bpy.data.objects.new('ROT_ROOT', None)
        bpy.context.scene.collection.objects.link(root)
        for ob in list(bpy.context.scene.objects):
            if ob is not root and ob.parent is None:
                ob.parent = root
        root.rotation_euler = (0.0, 0.0, math.pi / 2.0)
        bpy.context.view_layer.update()

    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.studio_light = 'studio.sl'
    scene.display.shading.color_type = 'MATERIAL'
    scene.display.shading.show_cavity = True
    scene.display.shading.show_shadows = True
    scene.display.shading.shadow_intensity = 0.35
    scene.render.resolution_x = 640
    scene.render.resolution_y = 360
    scene.render.image_settings.file_format = 'PNG'
    scene.world = bpy.data.worlds.new('W')
    scene.world.color = (0.93, 0.94, 0.96)

    bpy.ops.mesh.primitive_plane_add(size=18.0, location=(0, 0, -0.002))
    gnd = bpy.context.active_object
    gmat = bpy.data.materials.new('Ground')
    gmat.diffuse_color = (0.85, 0.87, 0.90, 1.0)
    gnd.data.materials.append(gmat)

    cam_data = bpy.data.cameras.new('Cam')
    cam_obj = bpy.data.objects.new('Cam', cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    for vname, loc, tgt, lens, ortho, oscale, hide_fl_tyre in VIEWS:
        hidden = []
        if hide_fl_tyre:
            for ob in bpy.data.objects:
                if ob.type == 'MESH' and any('Tyre' in (m.name if m else '') for m in ob.data.materials):
                    c = ob.matrix_world @ Vector((0, 0, 0))
                    if ('FL' in ob.name) or (c.x > 0.2 and c.y < -0.5):
                        ob.hide_render = True
                        hidden.append(ob)
        cam_obj.location = Vector(loc)
        cam_obj.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        cam_data.type = 'ORTHO' if ortho else 'PERSP'
        cam_data.ortho_scale = oscale
        cam_data.lens = lens
        scene.render.filepath = str(RAW / f'{tag}_{vname}.png')
        bpy.ops.render.render(write_still=True)
        for ob in hidden:
            ob.hide_render = False

render_glb(V1_GLB, True,  'v1')
render_glb(V2_GLB, False, 'v2')
print("[render_compare_v2] rendered 6 raw views to", RAW, flush=True)
