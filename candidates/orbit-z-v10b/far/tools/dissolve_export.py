
import bpy, sys, numpy as np
sys.path.insert(0,__file__.rsplit('/',1)[0])
from fixlib import load, pos, save

args=sys.argv[sys.argv.index('--')+1:]
src, dst, angle = args[0], args[1], float(args[2])
M=load(src); P=pos(M); I=M['idx'].reshape(-1,3); raw=M['raw']
mesh=bpy.data.meshes.new('m')
mesh.from_pydata(P.tolist(), [], I.tolist())
mesh.update()
obj=bpy.data.objects.new('m', mesh)
bpy.context.scene.collection.objects.link(obj)
bpy.context.view_layer.objects.active=obj
obj.select_set(True)
for poly, tri in zip(mesh.polygons, I):
    poly.material_index = int(raw[tri[0],9])*16 + int(raw[tri[0],10])
bpy.ops.object.mode_set(mode='EDIT')
import bmesh
bm=bmesh.from_edit_mesh(mesh)
bm.faces.ensure_lookup_table()
for f in bm.faces:
    mi=f.material_index
    mat=mi//16; grp=mi%16
    f.select = (grp==0 and mat!=28)
bmesh.update_edit_mesh(mesh)
bpy.ops.mesh.dissolve_limited(angle_limit=np.radians(angle), delimit={'MATERIAL'})
bpy.ops.mesh.quads_convert_to_tris(quad_method='BEAUTY', ngon_method='BEAUTY')
bpy.ops.object.mode_set(mode='OBJECT')
mesh=obj.data
mesh.calc_loop_triangles()
print('tris', len(mesh.loop_triangles), 'verts', len(mesh.vertices))

# map blender verts back to original vertex records by position
from collections import defaultdict
buckets=defaultdict(list)
for i,p in enumerate(P):
    buckets[tuple(np.rint(p*1e4).astype(int))].append(i)

new_tris=[]
new_raw_idx=[]
# We'll rebuild vertex buffer: keep all original vertices, append none if positions exist.
# For each output triangle, choose original vertex indices matching position AND material/group of face.
missing=0
out_idx=[]
for lt in mesh.loop_triangles:
    mi=mesh.polygons[lt.polygon_index].material_index
    mat=mi//16; grp=mi%16
    tri=[]
    for vi in lt.vertices:
        co=np.array(mesh.vertices[vi].co)
        key=tuple(np.rint(co*1e4).astype(int))
        cands=buckets.get(key)
        if not cands:
            # search nearby
            missing+=1
            cands=[]
            for kk,ids in buckets.items():
                if np.max(np.abs(np.array(kk)-np.array(key)))<=1:
                    cands.extend(ids)
        pick=None
        for c in cands:
            if raw[c,9]==mat and raw[c,10]==grp:
                pick=c; break
        if pick is None and cands:
            pick=cands[0]
        if pick is None:
            raise SystemExit('no vertex for '+str(key))
        tri.append(pick)
    # orient like original normal? keep blender order, check later
    out_idx.append(tri)
print('missing lookups', missing)
M['idx']=np.array(out_idx,dtype=np.int64).reshape(-1)
save(M,dst)
print('saved', dst, 'verts', len(M['raw']), 'tris', len(out_idx))
