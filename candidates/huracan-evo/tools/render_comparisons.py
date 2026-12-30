#!/usr/bin/env python3
"""
Render same-camera, same-light before/after comparisons + straight front/rear + orthographic side view
for Huracan EVO v1-appearance using Blender Cycles CPU (low samples, --threads 4).
"""
import math, os, struct, sys
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector

REPO = Path('/workspace/tianshi/huracan-evo/repo')
BASE_BIN = REPO / 'candidates/huracan-evo/qa/meshes/car13-near.bin'
V1_BIN   = REPO / 'candidates/huracan-evo/mesh/car13-near.bin'
TMP_DIR  = Path('/tmp/he_renders')
TMP_DIR.mkdir(parents=True, exist_ok=True)

MATS = {
    1:  ((0.46, 0.80, 0.05, 1.0), 0.65, 0.22, 0.48, (0,0,0)),
    2:  ((0.015, 0.025, 0.04, 1.0), 0.15, 0.08, 0.60, (0,0,0)),
    3:  ((0.025, 0.028, 0.032, 1.0), 0.45, 0.30, 0.15, (0,0,0)),
    4:  ((0.035, 0.038, 0.048, 1.0), 0.50, 0.26, 0.36, (0,0,0)),
    5:  ((0.012, 0.012, 0.016, 1.0), 0.00, 0.56, 0.00, (0,0,0)),
    6:  ((0.76, 0.81, 0.87, 1.0), 0.99, 0.14, 0.00, (0,0,0)),
    7:  ((0.36, 0.38, 0.41, 1.0), 0.93, 0.23, 0.33, (0,0,0)),
    8:  ((0.85, 0.94, 1.00, 1.0), 0.14, 0.11, 0.00, (0.85, 0.94, 1.0)),
    9:  ((1.00, 0.04, 0.01, 1.0), 0.23, 0.18, 0.40, (1.0, 0.06, 0.02)),
    10: ((0.018, 0.019, 0.022, 1.0), 0.00, 0.55, 0.00, (0,0,0)),
    11: ((0.24, 0.24, 0.25, 1.0), 0.78, 0.39, 0.00, (0,0,0)),
    12: ((0.95, 0.14, 0.02, 1.0), 0.40, 0.19, 0.54, (0,0,0)),
    13: ((1.00, 0.35, 0.03, 1.0), 0.15, 0.26, 0.00, (1.0, 0.35, 0.03)),
    14: ((0.015, 0.02, 0.028, 1.0), 0.43, 0.11, 0.32, (0,0,0)),
    16: ((0.012, 0.014, 0.018, 1.0), 0.18, 0.58, 0.00, (0,0,0)),
    19: ((0.023, 0.024, 0.027, 1.0), 0.12, 0.56, 0.00, (0,0,0)),
    25: ((0.02, 0.025, 0.03, 1.0), 0.28, 0.44, 0.00, (0,0,0)),
    27: ((0.38, 0.405, 0.438, 1.0), 0.76, 0.265, 0.00, (0,0,0)),
    28: ((0.90, 0.90, 0.90, 1.0), 0.05, 0.35, 0.00, (0,0,0)),
}

def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'AgX'

    world = bpy.data.worlds.new('StudioWorld')
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (0.14, 0.15, 0.17, 1.0)
    bg.inputs['Strength'].default_value = 1.1

    bpy.ops.mesh.primitive_plane_add(size=30.0, location=(0, 0, -0.001))
    fl = bpy.context.active_object
    fl.name = 'StudioFloor'
    fmat = bpy.data.materials.new('FloorMat')
    fmat.use_nodes = True
    bsdf = fmat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (0.09, 0.10, 0.11, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.35
    fl.data.materials.append(fmat)

    lights = [
        ('KeyLight',  (4.5, -5.0, 4.2), (0, 0, 0.5), 450, 4.0),
        ('FillLight', (-5.0, -3.5, 3.0), (0, 0, 0.5), 220, 5.0),
        ('RimLight',  (-3.5,  5.5, 3.5), (0, 0, 0.5), 320, 4.0),
        ('TopStrip',  (0.0,   0.0, 5.5), (0, 0, 0.5), 260, 6.0),
    ]
    for name, loc, tgt, energy, size in lights:
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        direction = Vector(tgt) - Vector(loc)
        lo.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        scene.collection.objects.link(lo)

    cam_d = bpy.data.cameras.new('Cam')
    cam_o = bpy.data.objects.new('Cam', cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o
    return scene, cam_o

def load_bin_into_scene(bin_path, tag):
    b = Path(bin_path).read_bytes()
    n, c = struct.unpack_from('<II', b, 0)
    wide = len(b) == 20 + n*12 + c*4
    raw = np.frombuffer(b, dtype=np.uint8, count=n*12, offset=20).reshape(n, 12)
    pos = raw[:, :6].copy().view('<i2').reshape(n, 3).astype(np.float64) / 10000.0
    nrm = raw[:, 6:9].copy().view(np.int8).astype(np.float64) / 127.0
    role = raw[:, 9]
    idx = np.frombuffer(b, dtype='<u4' if wide else '<u2', count=c, offset=20+n*12).reshape(-1, 3)

    for r_id in sorted(np.unique(role)):
        r_id = int(r_id)
        sub_t = idx[role[idx[:,0]] == r_id]
        if len(sub_t) == 0: continue
        used, inv = np.unique(sub_t, return_inverse=True)
        me = bpy.data.meshes.new(f'{tag}_r{r_id}')
        me.from_pydata([tuple(v) for v in pos[used]], [], [tuple(t) for t in inv.reshape(-1, 3)])
        me.update()
        me.polygons.foreach_set('use_smooth', [r_id in (1, 2, 4, 6, 7, 10, 14)] * len(me.polygons))
        try:
            me.normals_split_custom_set_from_vertices([tuple(v) for v in nrm[used]])
        except Exception:
            pass
        col, metal, rough, coat, emit = MATS.get(r_id, ((0.3,0.3,0.3,1.0), 0.3, 0.4, 0, (0,0,0)))
        mat = bpy.data.materials.new(f'{tag}_m{r_id}')
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get('Principled BSDF')
        bsdf.inputs['Base Color'].default_value = col
        bsdf.inputs['Metallic'].default_value = metal
        bsdf.inputs['Roughness'].default_value = rough
        if 'Coat Weight' in bsdf.inputs: bsdf.inputs['Coat Weight'].default_value = coat
        if any(emit):
            if 'Emission Color' in bsdf.inputs: bsdf.inputs['Emission Color'].default_value = (*emit, 1.0)
            if 'Emission Strength' in bsdf.inputs: bsdf.inputs['Emission Strength'].default_value = 3.5
        if r_id == 2 and 'Alpha' in bsdf.inputs:
            bsdf.inputs['Alpha'].default_value = 0.62
        me.materials.append(mat)
        obj = bpy.data.objects.new(f'{tag}_r{r_id}', me)
        bpy.context.scene.collection.objects.link(obj)

def set_cam(cam_o, loc, tgt, ortho=False, ortho_scale=5.2, lens=55.0):
    cam_o.location = loc
    direction = Vector(tgt) - Vector(loc)
    cam_o.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    if ortho:
        cam_o.data.type = 'ORTHO'
        cam_o.data.ortho_scale = ortho_scale
    else:
        cam_o.data.type = 'PERSP'
        cam_o.data.lens = lens

def render_set(bin_path, tag, views):
    scene, cam_o = setup_scene()
    load_bin_into_scene(bin_path, tag)
    for vname, loc, tgt, ortho, oscale, lens, res in views:
        scene.render.resolution_x, scene.render.resolution_y = res
        set_cam(cam_o, loc, tgt, ortho=ortho, ortho_scale=oscale, lens=lens)
        scene.render.filepath = str(TMP_DIR / f'{tag}_{vname}.png')
        bpy.ops.render.render(write_still=True)

def main():
    common_views = [
        ('front34', (3.7, -4.1, 1.25), (0.0, -0.10, 0.48), False, 5.2, 52.0, (800, 450)),
        ('rear34',  (3.7,  4.2, 1.25), (0.0,  0.15, 0.48), False, 5.2, 52.0, (800, 450)),
        ('side',    (6.0,  0.0, 0.58), (0.0,  0.00, 0.58), True,  5.2, 50.0, (1200, 480)),
    ]
    v1_extra = [
        ('front',   (0.0, -5.8, 0.58), (0.0,  0.00, 0.58), True,  2.8, 50.0, (800, 450)),
        ('rear',    (0.0,  5.8, 0.58), (0.0,  0.00, 0.58), True,  2.8, 50.0, (800, 450)),
    ]
    render_set(BASE_BIN, 'base', common_views)
    render_set(V1_BIN,   'v1',   common_views + v1_extra)
    print("Blender renders complete.")

if __name__ == '__main__':
    main()
