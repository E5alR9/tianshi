"""Lightweight Workbench preview of the converted engine-coordinate GLB."""
import bpy,sys,json
from pathlib import Path
from mathutils import Vector
args=sys.argv[sys.argv.index('--')+1:]
base=Path(args[0]).resolve()
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(base/'engine/BMW-i8-near-engine.glb'))
bpy.context.view_layer.update()
hubs={w:list(bpy.data.objects['SUSP_'+w].matrix_world.translation) for w in ('FL','FR','RL','RR')}
assert hubs['FL'][0]>0 and hubs['FL'][1]<0 and hubs['FR'][0]<0
out=base/'renders';out.mkdir(exist_ok=True)
(base/'data'/'blender_coordinates.json').write_text(json.dumps(hubs,indent=2)+'\n')
sc=bpy.context.scene
sc.render.engine='BLENDER_WORKBENCH'
sc.render.resolution_x=960;sc.render.resolution_y=540;sc.render.resolution_percentage=100
sc.display.shading.light='STUDIO';sc.display.shading.color_type='MATERIAL'
sc.display.shading.show_shadows=True;sc.display.shading.show_cavity=True
sc.world=bpy.data.worlds.new('world');sc.world.color=(.16,.16,.16)
for name,pos,scale in [
 ('side',(8,0,.65),5.4),
 ('front34',(5,-6,2.5),5.6),
 ('rear34',(-5,6,2.5),5.6)]:
 bpy.ops.object.camera_add(location=pos)
 cam=bpy.context.object
 cam.rotation_euler=(Vector((0,0,.62))-cam.location).to_track_quat('-Z','Y').to_euler()
 cam.data.type='ORTHO';cam.data.ortho_scale=scale;sc.camera=cam
 sc.render.filepath=str(out/f'i8_baseline_{name}.png')
 bpy.ops.render.render(write_still=True)
 bpy.data.objects.remove(cam,do_unlink=True)
