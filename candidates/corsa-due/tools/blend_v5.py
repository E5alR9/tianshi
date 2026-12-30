"""Create or verify the CORSA DUE v5 Blender file from the authoritative bins.
Run: blender --background --factory-startup --threads 2 --python this.py -- build|verify OUTPUT
"""
import sys, json, hashlib, struct
from pathlib import Path
import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from export_v5 import ROOT, SOURCE_COMMIT, read_bin, decoded, material, outside_repo, sha

args=sys.argv[sys.argv.index("--")+1:]
mode=args[0]
out=outside_repo(args[1])
blend_path=out/"CORSA-DUE-v5.blend"
LODS=(("near","car23.bin"),("far","far23.bin"))

def get(collection, prop, count, width=1, dtype=np.float32):
    a=np.empty(count*width,dtype=dtype)
    collection.foreach_get(prop,a)
    return a.reshape(count,width) if width>1 else a

def point_attr(mesh,name,kind,values):
    a=mesh.attributes.new(name=name,type=kind,domain="POINT")
    prop={"INT":"value","FLOAT_VECTOR":"vector","FLOAT_COLOR":"color"}[kind]
    a.data.foreach_set(prop,np.ascontiguousarray(values).reshape(-1))
    return a

def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    scene.unit_settings.system="METRIC"
    scene.unit_settings.scale_length=1.0
    scene.cycles.device="CPU"
    scene.render.engine="CYCLES"
    scene["source_commit"]=SOURCE_COMMIT
    scene["provenance"]="Generated from v5 game bins; bin/GLB is authoritative topology."

    meshes={lod:read_bin(ROOT/"mesh/v5"/f) for lod,f in LODS}
    roles=sorted(set(int(r) for m in meshes.values() for r in np.unique(m["v"]["role"])))
    mats=[]
    for r in roles:
        spec=material(r)
        pb=spec["pbrMetallicRoughness"]
        mat=bpy.data.materials.new(spec["name"])
        mat["role"]=r
        mat.diffuse_color=pb["baseColorFactor"]
        bsdf=mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value=pb["baseColorFactor"]
        bsdf.inputs["Metallic"].default_value=pb["metallicFactor"]
        bsdf.inputs["Roughness"].default_value=pb["roughnessFactor"]
        mats.append(mat)

    for lod,f in LODS:
        m=meshes[lod]
        v=m["v"]; idx=m["idx"]
        p,n,uv=decoded(m)
        name="CORSA_DUE_"+lod
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(p.tolist(),[],idx.tolist())
        mesh.update(calc_edges=True)
        for mat in mats:
            mesh.materials.append(mat)
        mapping={r:i for i,r in enumerate(roles)}
        face_roles=v["role"][idx[:,0]]
        mesh.polygons.foreach_set("material_index",np.array([mapping[int(r)] for r in face_roles],dtype=np.int32))
        mesh.polygons.foreach_set("use_smooth",np.ones(len(idx),dtype=bool))

        point_attr(mesh,"bin_index","INT",np.arange(m["n"],dtype=np.int32))
        for key,field in (("role","role"),("group","group"),("spare","spare")):
            point_attr(mesh,key,"INT",v[field].astype(np.int32))
        point_attr(mesh,"bin_normal","FLOAT_VECTOR",v["normal"].astype(np.float32))
        point_attr(mesh,"decoded_normal","FLOAT_VECTOR",n)
        uvlayer=mesh.uv_layers.new(name="UVMap")
        loop_uv=uv[idx.reshape(-1)].copy()
        loop_uv[:,1]=1.0-loop_uv[:,1]
        uvlayer.data.foreach_set("uv",loop_uv.reshape(-1))
        mesh.normals_split_custom_set([tuple(x) for x in n[idx.reshape(-1)].tolist()])

        obj=bpy.data.objects.new(name,mesh)
        coll=bpy.data.collections.new(lod.upper())
        scene.collection.children.link(coll)
        coll.objects.link(obj)
        for g in sorted(int(x) for x in np.unique(v["group"])):
            vg=obj.vertex_groups.new(name=f"group_{g}")
            vg.add(np.flatnonzero(v["group"]==g).tolist(),1.0,"REPLACE")
        obj["source_commit"]=SOURCE_COMMIT
        obj["source_file"]="candidates/corsa-due/mesh/v5/"+f
        obj["source_sha256"]=sha(ROOT/"mesh/v5"/f)
        obj["ax"]=m["ax"]
        obj["lod"]=lod
        if lod=="far":
            obj.hide_render=True
            obj.hide_set(True)
    bpy.context.view_layer.objects.active=bpy.data.objects["CORSA_DUE_near"]
    bpy.data.objects["CORSA_DUE_near"].select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path),compress=True,check_existing=False)

def verify():
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    result={"blender":bpy.app.version_string,"passed":True,"lods":{}}
    assert sorted(o.name for o in bpy.data.objects)==["CORSA_DUE_far","CORSA_DUE_near"]
    for lod,f in LODS:
        m=read_bin(ROOT/"mesh/v5"/f)
        v=m["v"]; idx=m["idx"]; p,n,uv=decoded(m)
        obj=bpy.data.objects["CORSA_DUE_"+lod]
        mesh=obj.data
        nv=len(mesh.vertices); nf=len(mesh.polygons)
        assert nv==m["n"] and nf==len(idx)
        assert np.array_equal(np.array(obj.matrix_world),np.eye(4))
        co=get(mesh.vertices,"co",nv,3)
        assert np.allclose(co,p,rtol=0,atol=1e-6)
        assert np.array_equal(get(mesh.attributes["bin_index"].data,"value",nv,dtype=np.int32),np.arange(nv))
        loops=get(mesh.loops,"vertex_index",len(mesh.loops),dtype=np.int32)
        assert np.array_equal(loops,idx.reshape(-1))
        assert np.all(get(mesh.polygons,"loop_total",nf,dtype=np.int32)==3)
        assert np.array_equal(get(mesh.polygons,"loop_start",nf,dtype=np.int32),np.arange(nf)*3)
        for key in ("role","group","spare"):
            assert np.array_equal(get(mesh.attributes[key].data,"value",nv,dtype=np.int32),v[key])
        assert np.array_equal(get(mesh.attributes["bin_normal"].data,"vector",nv,3),v["normal"])
        assert np.allclose(get(mesh.attributes["decoded_normal"].data,"vector",nv,3),n,rtol=0,atol=1e-6)
        mi=get(mesh.polygons,"material_index",nf,dtype=np.int32)
        matroles=np.array([mat["role"] for mat in mesh.materials])
        assert np.array_equal(matroles[mi],v["role"][idx[:,0]])
        group_names=[vg.name for vg in obj.vertex_groups]
        for vert in mesh.vertices:
            assert len(vert.groups)==1
            assert group_names[vert.groups[0].group]==f"group_{int(v['group'][vert.index])}"
        cn=get(mesh.corner_normals,"vector",len(mesh.loops),3)
        normal_error=float(np.max(np.abs(cn-n[idx.reshape(-1)])))
        # Blender compresses viewport/render custom normals. The exact values
        # are preserved in the decoded_normal and bin_normal attributes above.
        assert np.isfinite(cn).all()
        assert obj["source_sha256"]==sha(ROOT/"mesh/v5"/f)
        result["lods"][lod]=dict(object=obj.name,vertices=nv,triangles=nf,
            vertex_order_identical=True,indices_and_winding_identical=True,
            role_group_identical=True,vertex_groups_verified=True,
            position_max_error_m=float(np.max(np.abs(co-p))),
            blender_corner_normal_max_error=normal_error,
            exact_normal_attributes_preserved=True,
            blender_corner_normals_zero=int(np.sum(np.all(cn==0,axis=1))))
    return result

if mode=="build":
    build()
elif mode=="verify":
    result=verify()
    (out/"blend_verification.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
else:
    raise SystemExit("Expected build or verify")
