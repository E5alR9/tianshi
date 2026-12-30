# usage: blender -b --python render_hub_far.py -- input.glb outprefix [samples]
# Straight-on hub close-ups (left side -x and right side +x), same lights as render_m1.py.
import bpy, sys, math
from mathutils import Vector
args=sys.argv[sys.argv.index('--')+1:]
src, prefix = args[0], args[1]
samples = int(args[2]) if len(args)>2 else 32
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
scene=bpy.context.scene
scene.render.engine='CYCLES'; scene.cycles.device='CPU'; scene.cycles.samples=samples; scene.cycles.use_denoising=True
scene.render.resolution_x=900; scene.render.resolution_y=900
scene.view_settings.view_transform='AgX' if 'AgX' in [i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'
world=bpy.data.worlds.new('w'); scene.world=world; world.use_nodes=True
bg=world.node_tree.nodes['Background']; bg.inputs[0].default_value=(0.55,0.6,0.68,1); bg.inputs[1].default_value=0.9
bpy.ops.mesh.primitive_plane_add(size=60, location=(0,0,-0.002))
g=bpy.context.object; gm=bpy.data.materials.new('ground'); gm.use_nodes=True
gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(0.18,0.18,0.19,1)
gm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=0.35
g.data.materials.append(gm)
def area(name,loc,size,power,rot):
    l=bpy.data.lights.new(name,'AREA'); l.shape='RECTANGLE'; l.size=size; l.size_y=size*0.4; l.energy=power
    o=bpy.data.objects.new(name,l); scene.collection.objects.link(o); o.location=loc; o.rotation_euler=rot
area('top',(0,0,6),8,2500,(0,0,0))
area('left',(-5,-2,3),6,1800,(math.radians(60),0,math.radians(-70)))
area('right',(5,3,3),6,1800,(math.radians(60),0,math.radians(120)))
area('front',(0,-6,2.5),6,1200,(math.radians(70),0,0))
cam_data=bpy.data.cameras.new('cam'); cam=bpy.data.objects.new('cam',cam_data); scene.collection.objects.link(cam); scene.camera=cam
cam_data.type='ORTHO'; cam_data.ortho_scale=0.36
views={
 'hubaxial_FL': ((-3.0,-1.446,0.372),(-1.0,-1.446,0.372)),
 'hubaxial_RL': ((-3.0,1.436,0.372),(-1.0,1.436,0.372)),
 'hubaxial_FR': ((3.0,-1.446,0.372),(1.0,-1.446,0.372)),
}
for name,(c,t) in views.items():
    cam.location=c
    d=Vector(t)-cam.location
    cam.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=f'{prefix}_{name}.png'
    bpy.ops.render.render(write_still=True)
