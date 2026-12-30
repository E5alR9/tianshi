"""Render v2 and v3 with identical camera and Workbench studio light.
Usage: blender -b --factory-startup --python render_compare_v3.py -- <v2_dir> <v3_dir> <raw_dir>
"""
import sys
from pathlib import Path
import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
V2 = Path(args[0]).resolve(); V3 = Path(args[1]).resolve(); RAW = Path(args[2]).resolve()
RAW.mkdir(parents=True, exist_ok=True)

VIEWS = [
    ('near', '34_front', (3.7, -4.4, 1.55), (0.0, -0.1, 0.58), 45.0, False, 5.3),
    ('near', 'side',     (7.0,  0.0, 0.65), (0.0,  0.0, 0.65), 45.0, True,  5.3),
    ('near', 'rear',     (-3.6, 4.6, 1.45), (0.0,  0.3, 0.60), 45.0, False, 5.3),
    ('far',  'far_34_rear', (-3.8, 4.4, 1.45), (0.0, 0.3, 0.60), 45.0, False, 5.3),
    ('far',  'far_side', (7.0, 0.0, 0.65), (0.0, 0.0, 0.65), 45.0, True, 5.3),
]

def render(glb, tag, lod):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb))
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
    for vlod, vname, loc, tgt, lens, ortho, oscale in VIEWS:
        if vlod != lod:
            continue
        cam_obj.location = Vector(loc)
        cam_obj.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        cam_data.type = 'ORTHO' if ortho else 'PERSP'
        cam_data.ortho_scale = oscale
        cam_data.lens = lens
        scene.render.filepath = str(RAW / f'{tag}_{lod}_{vname}.png')
        bpy.ops.render.render(write_still=True)

for lod in ('near', 'far'):
    render(V2 / f'BMW-i8-v2-{lod}.glb', 'v2', lod)
    render(V3 / f'BMW-i8-v3-{lod}.glb', 'v3', lod)
print('[render_compare_v3] done', flush=True)
