"""Render 5-view comparisons (2-panel public + 3-panel private) + Cabin/Interior close-up for v6 Stage 2."""
import subprocess, sys
from pathlib import Path
import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
V4_GLB = Path(args[0]).resolve()
V6_GLB = Path(args[1]).resolve()
PUB_IMG = Path(args[2]).resolve()
PRIV_CMP = Path(args[3]).resolve()
REF_DIR = Path(args[4]).resolve()
PUB_IMG.mkdir(parents=True, exist_ok=True)
PRIV_CMP.mkdir(parents=True, exist_ok=True)
TMP = Path('/tmp/v6_renders')
TMP.mkdir(parents=True, exist_ok=True)

VIEWS = {
    'side':     ((+8.5,  0.0, 0.72), (0.0,  0.0, 0.64), 'ORTHO', 5.2, REF_DIR / 'ref_side.jpg'),
    'front':    (( 0.0, -7.0, 0.68), (0.0, -0.5, 0.58), 'ORTHO', 2.6, REF_DIR / 'ref_front.jpg'),
    'rear':     (( 0.0, +7.0, 0.70), (0.0, +0.5, 0.60), 'ORTHO', 2.6, REF_DIR / 'ref_rear.jpg'),
    '34_front': ((+4.2, -5.2, 1.45), (0.0, -0.1, 0.56), 'PERSP', 48.0, REF_DIR / 'ref_34_front.jpg'),
    '34_rear':  ((+4.2, +5.2, 1.50), (0.0, +0.1, 0.58), 'PERSP', 48.0, REF_DIR / 'ref_34_rear.jpg'),
}

def setup_workbench_scene(glb_path, glass_alpha=0.50):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.studio_light = 'studio.sl'
    scene.display.shading.color_type = 'MATERIAL'
    scene.display.shading.show_specular_highlight = True
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = 'BOTH'
    scene.display.shading.show_xray = False
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.world = bpy.data.worlds.new('W')
    scene.world.color = (0.93, 0.94, 0.96)

    for m in bpy.data.materials:
        if m.use_nodes and m.node_tree:
            bsdf = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if bsdf:
                bc = bsdf.inputs['Base Color'].default_value
                a = glass_alpha if m.name == 'Dark laminated glass' else 1.0
                m.diffuse_color = (bc[0], bc[1], bc[2], a)
                m.metallic = bsdf.inputs['Metallic'].default_value
                m.roughness = bsdf.inputs['Roughness'].default_value
    cam_data = bpy.data.cameras.new('Cam')
    cam = bpy.data.objects.new('Cam', cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    return scene, cam, cam_data

def render_model(glb_path, tag):
    scene, cam, cam_data = setup_workbench_scene(glb_path, glass_alpha=0.55)
    for vname, (pos, tgt, ctype, lens, _) in VIEWS.items():
        cam.location = Vector(pos)
        cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam_data.type = ctype
        if ctype == 'ORTHO': cam_data.ortho_scale = lens
        else: cam_data.lens = lens
        scene.render.filepath = str(TMP / f'{tag}_{vname}.png')
        bpy.ops.render.render(write_still=True)

    # Extra Stage 2 Cabin & LHD Interior close-up (split: left=exterior cabin/louvers/Hofmeister, right=glass-hidden LHD interior!)
    if tag == 'v6':
        # 1) Exterior cabin close-up (double-bubble roof, shark fin, Hofmeister kink, stepped louvers, dual-post mirror)
        cam.location = Vector((+2.45, +1.55, 1.88))
        cam.rotation_euler = (Vector((0.0, 0.45, 0.96)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam_data.type = 'PERSP'; cam_data.lens = 45.0
        scene.render.filepath = str(TMP / 'v6_cabin_ext.png')
        bpy.ops.render.render(write_still=True)

        # 2) LHD Interior close-up (hide glass temporarily so dashboard, iDrive screen, bucket seats & +X steering wheel are crystal clear!)
        for ob in bpy.data.objects:
            if ob.type == 'MESH' and any(m.name == 'Dark laminated glass' for m in ob.data.materials):
                ob.hide_render = True
        cam.location = Vector((+1.65, +0.95, 1.62))
        cam.rotation_euler = (Vector((+0.12, -0.30, 0.72)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam_data.type = 'PERSP'; cam_data.lens = 38.0
        scene.render.filepath = str(TMP / 'v6_cabin_int.png')
        bpy.ops.render.render(write_still=True)

render_model(V4_GLB, 'v4')
render_model(V6_GLB, 'v6')

for vname, (_, _, _, _, ref_path) in VIEWS.items():
    p_v4 = TMP / f'v4_{vname}.png'
    p_v6 = TMP / f'v6_{vname}.png'
    pub_dst = PUB_IMG / f'v6_compare_{vname}.png'
    subprocess.run([
        'ffmpeg', '-y', '-loglevel', 'error',
        '-i', str(p_v4), '-i', str(p_v6),
        '-filter_complex',
        "[0:v]drawtext=text='v4':x=18:y=16:fontsize=30:fontcolor=black:box=1:boxcolor=white@0.7:boxborderw=6[l];"
        "[1:v]drawtext=text='v6 (Stage 2)':x=18:y=16:fontsize=30:fontcolor=black:box=1:boxcolor=white@0.7:boxborderw=6[r];"
        "[l][r]hstack=inputs=2",
        str(pub_dst),
    ], check=True)
    priv_dst = PRIV_CMP / f'v6_compare_{vname}_3panel.png'
    subprocess.run([
        'ffmpeg', '-y', '-loglevel', 'error',
        '-i', str(p_v4), '-i', str(p_v6), '-i', str(ref_path),
        '-filter_complex',
        "[0:v]drawtext=text='v4':x=18:y=16:fontsize=30:fontcolor=black:box=1:boxcolor=white@0.7:boxborderw=6[a];"
        "[1:v]drawtext=text='v6 (Stage 2)':x=18:y=16:fontsize=30:fontcolor=black:box=1:boxcolor=white@0.7:boxborderw=6[b];"
        "[2:v]scale=960:540:force_original_aspect_ratio=decrease,pad=960:540:(ow-iw)/2:(oh-ih)/2:color=white,"
        "drawtext=text='Real i8 (Commons)':x=18:y=16:fontsize=30:fontcolor=black:box=1:boxcolor=white@0.7:boxborderw=6[c];"
        "[a][b][c]hstack=inputs=3",
        str(priv_dst),
    ], check=True)
    print(f'[render_compare_v6] wrote {pub_dst.name} & {priv_dst.name}', flush=True)

# Stitch Cabin & LHD Interior close-up (public & private)
cabin_dst = PUB_IMG / 'v6_closeup_cabin.png'
subprocess.run([
    'ffmpeg', '-y', '-loglevel', 'error',
    '-i', str(TMP / 'v6_cabin_ext.png'), '-i', str(TMP / 'v6_cabin_int.png'),
    '-filter_complex',
    "[0:v]drawtext=text='v6 Cabin Exterior (Roof/Hofmeister/Louvers)':x=18:y=16:fontsize=26:fontcolor=black:box=1:boxcolor=white@0.75:boxborderw=6[l];"
    "[1:v]drawtext=text='v6 LHD Interior (+X Steering / Seats / iDrive)':x=18:y=16:fontsize=26:fontcolor=black:box=1:boxcolor=white@0.75:boxborderw=6[r];"
    "[l][r]hstack=inputs=2",
    str(cabin_dst),
], check=True)
print('[render_compare_v6] wrote v6_closeup_cabin.png', flush=True)
