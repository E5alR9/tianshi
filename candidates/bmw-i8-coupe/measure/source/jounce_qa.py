import bpy,json,math,sys,hashlib,collections
from pathlib import Path
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
P=Path(sys.argv[-1]);result={}
def extract(obs):
 vv=[];ff=[];labels=[]
 for o in obs:
  off=len(vv);vv.extend(o.matrix_world@v.co for v in o.data.vertices);o.data.calc_loop_triangles()
  ff.extend(tuple(off+i for i in t.vertices) for t in o.data.loop_triangles);labels.extend([o.name]*len(o.data.loop_triangles))
 return vv,ff,labels
def tree(data):return BVHTree.FromPolygons(data[0],data[1],all_triangles=True,epsilon=0)
def transform(d,c,R,dz):return ([c+Vector((0,0,dz))+R@(p-c) for p in d[0]],d[1],d[2])
for f in sorted(P.glob('*.glb')):
 bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(f));bpy.context.view_layer.update()
 ms=[o for o in bpy.context.scene.objects if o.type=='MESH'];body=[o for o in ms if not o.parent];static_data=extract(body);static=tree(static_data)
 c={key:bpy.data.objects['WHEEL_'+key].matrix_world.translation.copy() for key in ['FL','FR','RL','RR']};wb=abs(c['FL'].x-c['RL'].x);checks=[]
 for key in c:
  wheel=bpy.data.objects['WHEEL_'+key];susp=bpy.data.objects['SUSP_'+key];assert wheel.parent==susp
  cal=[o for o in susp.children if o.type=='MESH' and any('Caliper' in k.name for k in o.data.materials)];tire=[o for o in wheel.children if o.type=='MESH' and any(k.name.startswith('Tyre') for k in o.data.materials)];assert len(cal)==len(tire)==1
  td=extract(tire);kd=extract(cal);cc=c[key];angles=[0.0]
  if key.startswith('F'):
   base=wb/math.tan(.52)
   angles=[-math.atan(wb/(base-cc.y)),0,math.atan(wb/(base+cc.y))] # front=-X; +yaw turns toward -Y, so negative Y is inner
  elif f.name.startswith('Jesko-'):angles=[-math.radians(5),0,math.radians(5)]
  for dz in [-.22,-.10,0,.06,.12,.16]:
   for a in angles:
    R=Matrix.Rotation(a,3,'Z');ct=tree(transform(kd,cc,R,dz));cb=static.overlap(ct)
    for spin in [0,math.pi/4,math.pi/2]:
     S=Matrix.Rotation(spin,3,'Y');tt=tree(transform(td,cc,R@S,dz));bh=static.overlap(tt);tc=tt.overlap(ct)
     checks.append(dict(wheel=key,travelM=dz,steerRadians=a,spinRadians=spin,bodyTyrePairs=len(bh),bodyTyreParts=dict(collections.Counter(static_data[2][i] for i,j in bh)),bodyCaliperPairs=len(cb),tyreCaliperPairs=len(tc)))
 result[f.name]=dict(sha256=hashlib.sha256(f.read_bytes()).hexdigest(),meshCount=len(ms),triangles=sum(len(o.data.loop_triangles) for o in ms),frontToRearAxleM=wb,centers={k:list(v) for k,v in c.items()},poses=checks,total=len(checks),bodyTyreOverlapPoses=sum(p['bodyTyrePairs']>0 for p in checks),bodyCaliperOverlapPoses=sum(p['bodyCaliperPairs']>0 for p in checks),tyreCaliperOverlapPoses=sum(p['tyreCaliperPairs']>0 for p in checks))
 print(f.name,len(checks),result[f.name]['bodyTyreOverlapPoses'],result[f.name]['bodyCaliperOverlapPoses'],result[f.name]['tyreCaliperOverlapPoses'],flush=True)
 (P/'jounce-qa.json').write_text(json.dumps(result,indent=2))
