# usage: blender -b --python render_m1.py -- input.glb outprefix [samples]
# Same camera/light setup as tools/render.py + v9/tools/render_v9.py close-ups, plus wheel close-ups.
import bpy, sys, math
from mathutils import Vector
args=sys.argv[sys.argv.index('--')+1:]
src, prefix = args[0], args[1]
samples = int(args[2]) if len(args)>2 else 32
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
scene=bpy.context.scene
scene.render.engine='CYCLES'
scene.cycles.device='CPU'
scene.cycles.samples=samples
scene.cycles.use_denoising=True
scene.render.resolution_x=1280; scene.render.resolution_y=800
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
    return o
area('top',(0,0,6),8,2500,(0,0,0))
area('left',(-5,-2,3),6,1800,(math.radians(60),0,math.radians(-70)))
area('right',(5,3,3),6,1800,(math.radians(60),0,math.radians(120)))
area('front',(0,-6,2.5),6,1200,(math.radians(70),0,0))
cam_data=bpy.data.cameras.new('cam'); cam=bpy.data.objects.new('cam',cam_data); scene.collection.objects.link(cam); scene.camera=cam
cam_data.lens=60
target=Vector((0,0,0.55))
views={
 'front34': (6.2,-6.6,2.6),
 'rear34': (-6.0,6.8,2.6),
 'side': (8.5,0.0,1.1),
}
for name,(x,y,z) in views.items():
    cam.location=(x,y,z)
    d=target-cam.location
    cam.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
    cam_data.type='ORTHO' if name=='side' else 'PERSP'
    cam_data.ortho_scale=5.8
    scene.render.filepath=f'{prefix}_{name}.png'
    bpy.ops.render.render(write_still=True)
cam_data.type='PERSP'
cam_data.lens=70
scene.render.resolution_x=1100
# wheel close-ups on the right side (+x): front wheel centre ~(1.03,-1.446,0.372), rear ~(1.07,1.436,0.372)
close={
 'wheel_front': ((2.6,-2.3,0.75),(0.95,-1.446,0.37)),
 'wheel_rear': ((2.6,2.3,0.75),(0.98,1.436,0.37)),
 'hub_front': ((1.75,-1.75,0.50),(1.07,-1.446,0.372)),
 'wheel_front_left': ((-2.6,-2.3,0.75),(-0.95,-1.446,0.37)),
}
for name,(c,t) in close.items():
    cam.location=c
    d=Vector(t)-cam.location
    cam.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=f'{prefix}_{name}.png'
    bpy.ops.render.render(write_still=True)
